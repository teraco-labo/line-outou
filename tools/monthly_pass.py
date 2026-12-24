#!/usr/bin/env python3
"""毎月1日：4桁の番号を新しくして、てらこ図書館を作り直す（2026-12-24・段1）。

  python3 tools/monthly_pass.py            # 練習。使い捨ての番号で一時フォルダに作って確かめるだけ。何も変えない
  python3 tools/monthly_pass.py --apply    # 本番。student_pass を新しくして図書館を作り直す（藤崎さんのOKのあと）

- 番号は画面にもログにも出さない。置き場は ~/.config/teraco/student_pass だけ
- push も LINE の送信もしない
- --apply のあとは、ほかのセッションが図書館を作り直しても新しい番号になる。間をあけずに push と LINE のお知らせへ進む
- 今月もう新しくしてあれば止まる（2回変えると、お知らせした番号で開かなくなる）。やり直すときだけ --force
"""
import os, secrets, shutil, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONF = Path.home() / ".config/teraco"
PASS = CONF / "student_pass"
MADE = ["index.html", "archive.html", "students.lock", "students-check.lock"]
# 番号は環境変数で渡し、合っていれば ok とだけ出す
CHECK_JS = """
const fs=require('fs'),c=globalThis.crypto||require('crypto').webcrypto,b=s=>Buffer.from(s,'base64');
(async()=>{for(const f of ['students-check.lock','students.lock']){const x=JSON.parse(fs.readFileSync(f,'utf8'));
const k0=await c.subtle.importKey('raw',new TextEncoder().encode(process.env.P),'PBKDF2',false,['deriveKey']);
const k=await c.subtle.deriveKey({name:'PBKDF2',salt:b(x.salt),iterations:x.iter,hash:'SHA-256'},k0,{name:'AES-GCM',length:256},false,['decrypt']);
const t=new TextDecoder().decode(await c.subtle.decrypt({name:'AES-GCM',iv:b(x.iv)},k,b(x.data)));
if(f==='students-check.lock'?t!=='teraco-students-ok':!t.includes('限定動画'))process.exit(4);}console.log('ok')})().catch(()=>process.exit(5));
"""


def read(p):
    return p.read_text().strip() if p.exists() else ""


def new_number():
    """今の番号・講師用と同じもの、並びが単純なものは避ける。"""
    ng = {read(PASS), read(CONF / "lecturer_pass")}
    while True:
        n = f"{secrets.randbelow(10000):04d}"
        steps = {int(b) - int(a) for a, b in zip(n, n[1:])}
        if n not in ng and steps not in ({0}, {1}, {-1}):
            return n


def write_pass(path, n):
    tmp = path.with_name(path.name + ".new")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(n + "\n")
    os.replace(tmp, path)


def opens(root, n):
    r = subprocess.run(["node", "-e", CHECK_JS], cwd=root, env={**os.environ, "P": n}, capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == "ok"


def build(root, pass_file):
    subprocess.run([sys.executable, str(root / "tools/build_library.py"), "--lock"], check=True,
                   env={**os.environ, "STUDENT_PASS_FILE": str(pass_file)})


def git(*a):
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True, text=True).stdout.strip()


def rehearse():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "lib"
        root.mkdir()
        shutil.copytree(ROOT / "tools", root / "tools")
        shutil.copy(ROOT / "library.json", root)
        n, pf = new_number(), Path(d) / "pass"
        write_pass(pf, n)
        build(root, pf)
        if not opens(root, n) or opens(root, new_number() + "x"):
            sys.exit("練習：NG（正しい番号で開かない、または違う番号で開く）")
        if "限定動画" in (root / "index.html").read_text(encoding="utf-8"):
            sys.exit("練習：NG（限定動画の棚が鍵の外に出ている）")
    print("練習：OK（正しい番号で開く・違う番号では開かない・棚は鍵の中）。本物の番号と図書館は変えていません")


def apply():
    if PASS.exists() and "--force" not in sys.argv:
        if f"{datetime.fromtimestamp(PASS.stat().st_mtime):%Y-%m}" == f"{datetime.now():%Y-%m}":
            sys.exit("今月の番号はもう新しくなっています。やり直すときだけ --force を付けてください")
    git("fetch", "-q", "origin")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main") or git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("このフォルダは公開中の最新版と同じではありません。最新の origin/main から作った写しで動かしてください")
    old = read(PASS)
    before = {f: (ROOT / f).read_bytes() for f in MADE if (ROOT / f).exists()}
    n = new_number()
    write_pass(PASS, n)
    try:
        build(ROOT, PASS)
        if not opens(ROOT, n):
            raise RuntimeError("新しい番号で開きません")
    except BaseException as err:
        if old:
            write_pass(PASS, old)
        for f, b in before.items():
            (ROOT / f).write_bytes(b)
        sys.exit(f"失敗したので、番号も図書館も元に戻しました：{type(err).__name__}")
    print("新しい番号で図書館を作り直しました（番号は student_pass の中だけ）。まだ公開していません")
    print("次：藤崎さんのOK → 図書館を公開 → 新しい番号で開くか確認 → LINE でお知らせ")


if __name__ == "__main__":
    apply() if "--apply" in sys.argv else rehearse()
