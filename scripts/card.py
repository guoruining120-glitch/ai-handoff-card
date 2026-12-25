"""Build a compact Markdown handoff from a local, reviewed JSON manifest."""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("清单出现同名字段")
    return data


def one_line(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("请使用非空单行文字")
    return re.sub(r"([\\\x60*{}\[\]()#+\-.!_>|<~&])", r"\\\1", value.strip())


def fingerprint(root, rel):
    if not isinstance(rel, str) or ":" in rel or "\\" in rel:
        raise ValueError("请用正斜线分隔相对路径")
    path = root
    for part in rel.split("/"):
        if part in ("", ".", "..") or part.endswith((" ", ".")):
            raise ValueError("不接受绝对路径、空路径段或上级目录")
        path = path / part
        item = path.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, "st_file_attributes", 0) & 1024:
            raise ValueError("不读取链接或重解析点")
    if not stat.S_ISREG(item.st_mode) or not path.resolve().is_relative_to(root):
        raise ValueError("请使用项目内的普通文件")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        end = os.fstat(stream.fileno())
    for current in (end, path.stat()):
        if any(getattr(item, k) != getattr(current, k)
               for k in ("st_size", "st_mtime_ns", "st_ino", "st_dev")):
            raise ValueError("文件在核对期间有变化")
    return digest.hexdigest()


def render(manifest):
    data = json.loads(manifest.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    fields = {"任务和当前版", "边界", "已验证", "待核", "下一步", "文件"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("请保留示例中的六个字段")
    lines = ["# " + one_line(data["任务和当前版"]), "",
             "> 历史交接记录。执行前核实当前要求与证据。", "",
             "**当前边界**　" + one_line(data["边界"])]
    for label in ("已验证", "待核"):
        entries = data[label]
        if not isinstance(entries, list):
            raise ValueError("已验证与待核须使用数组")
        lines.extend(["", "## " + label, ""])
        lines.extend("- " + one_line(x) for x in (entries or ["暂无记录"]))
    lines.extend(["", "## 下一步和通过条件", "", one_line(data["下一步"])])
    files = data["文件"]
    if not isinstance(files, dict):
        raise ValueError("文件须使用代号和路径的对应表")
    if files:
        lines.extend(["", "## 文件指纹（SHA-256）", ""])
    for alias, rel in sorted(files.items()):
        if not re.fullmatch(r"[A-Z][0-9]{0,3}", alias):
            raise ValueError("文件代号使用一个大写字母，可加至多三位数字")
        lines.append(f"- {alias}  " + fingerprint(manifest.resolve().parent, rel))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="生成或复核项目交接卡")
    parser.add_argument("manifest", type=Path, help="本地 UTF-8 JSON 清单")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--save", type=Path, help="写入新建的 Markdown 文件")
    group.add_argument("--check", type=Path, help="与已有 Markdown 卡片比对")
    args = parser.parse_args()
    try:
        card = render(args.manifest)
        if args.check:
            if args.check.read_text(encoding="utf-8-sig") != card:
                print("交接内容有变化。请复核卡片、清单与文件版本。")
                return 1
            print("卡片文字与所列文件指纹一致。仍须核实业务结论。")
        elif args.save:
            with args.save.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(card)
            print("已创建交接卡。分享前请检查正文与文件指纹。")
        else:
            print(card, end="")
    except FileExistsError:
        parser.error("输出已存在，请另取文件名")
    except (OSError, UnicodeError, RuntimeError):
        parser.error("无法读取或写入，请检查文件、权限和编码")
    except json.JSONDecodeError:
        parser.error("请检查 JSON 格式")
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
