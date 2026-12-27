#!/usr/bin/python3 -I
"""Local, temporary KOS PC Manager UI preview. No update/service installation."""
import signal, tarfile, hashlib, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

SHA = "81b8540fd31a1be6cb9aa2bafaa9e757d0f85cc879bebc63cb4b91dbeed483d9"
ZIP = "华为擎云助手_1.0.6.180_KOS.zip"
DEB = "com.huawei.pcmanager_1.0.6.180_arm64.deb"
APP = "/opt/apps/com.huawei.pcmanager/files"

def require(cond, msg):
    if not cond:
        raise SystemExit(msg)

def prepare(src, tmp):
    dst = tmp / "package.deb"
    require(src.stat().st_size < 160 * 1024**2, "包大小异常")
    if src.suffix == ".zip":
        with zipfile.ZipFile(src) as z:
            files = [i for i in z.infolist() if Path(i.filename).name == DEB]
            require(len(files) == 1 and files[0].file_size < 160*1024**2, "未找到匹配的 KOS 软件包")
            data = z.read(files[0])
    else:
        data = src.read_bytes()
    require(hashlib.sha256(data).hexdigest() == SHA, "DEB 与本次研究的 KOS 版本不匹配，已停止")
    dst.write_bytes(data)
    # GNU tar on this kernel cannot create nested paths. Unpack only the verified data payload.
    with subprocess.Popen(["/usr/bin/dpkg-deb", "--fsys-tarfile", dst], stdout=subprocess.PIPE) as proc:
        with tarfile.open(mode="r|",fileobj=proc.stdout) as tf:
            tf.extractall(tmp/"pkg", members=(a for a in tf if not (a.issym() and a.name.endswith("/node_gyp_bins/python3"))), filter="data")
        proc.stdout.read()
        require(proc.wait()==0,"解包失败")
    return tmp/"pkg"/APP.lstrip("/")

def main():
    if len(sys.argv) > 2 or "--help" in sys.argv:
        print("python3 -I preview.py [原版 KOS ZIP 或 DEB]  仅本地 X11 界面预览，关闭后清除临时文件")
        return
    require(os.geteuid() != 0, "请在普通用户图形终端运行，勿用 sudo")
    require(os.uname().machine == "aarch64", "仅供 ARM64 使用")
    display = os.environ.get("DISPLAY", "")
    match = re.fullmatch(r":([0-9]+)(?:\.[0-9]+)?",display)
    require(match, "需要本地 X11 或 Xwayland 会话")
    x = "/tmp/.X11-unix/X"+match[1]
    require(Path(x).is_socket(), "找不到本地 X11 套接字")
    require(Path("/usr/bin/bwrap").is_file(), "缺少 bubblewrap，已停止")
    src = Path(sys.argv[1]) if len(sys.argv)==2 else Path(__file__).resolve().with_name(ZIP)
    require(src.is_file(), "请在参数中指定本次的华为擎云助手 KOS 压缩包")
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="l420-preview-") as t:
        tmp = Path(t)
        files = prepare(src, tmp)
        args = ["/usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
                "--cap-drop","ALL","--clearenv","--ro-bind","/usr","/usr","--symlink","usr/bin","/bin",
                "--symlink","usr/lib","/lib","--symlink","usr/sbin","/sbin",
                "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--tmpfs","/run",
                "--dir","/var/log","--dir","/home/preview","--perms","0700","--dir","/run/user-preview",
                "--ro-bind",str(files),APP,"--symlink",APP+"/config","/opt/com.huawei.pcmanager/config",
                "--symlink",APP+"/resources","/opt/com.huawei.pcmanager/resources",
                "--ro-bind",x,x,"--chdir",APP]
        for path in ("ld.so.cache","fonts","os-release","nsswitch.conf","localtime"):
            f=Path("/etc")/path
            if f.exists():
                args += ["--ro-bind",str(f),str(f)]
        for attr in ("sys_vendor","product_name","product_sku","board_name","bios_version"):
            f=Path("/sys/devices/virtual/dmi/id")/attr
            if f.exists() and os.access(f,os.R_OK):
                args += ["--ro-bind",str(f),str(f)]
        args += ["--symlink","/sys/devices/virtual/dmi/id","/sys/class/dmi/id"]
        for name, data in (("passwd",f"preview:x:{os.getuid()}:{os.getgid()}:preview:/home/preview:/bin/sh\n"),
                           ("group",f"preview:x:{os.getgid()}:\n"),("machine-id",os.urandom(16).hex()+"\n")):
            (tmp/name).write_text(data)
            args += ["--ro-bind",str(tmp/name),"/etc/"+name]
        env = dict(HOME="/home/preview",USER="preview",XDG_RUNTIME_DIR="/run/user-preview",DISPLAY=display,
                   PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="C.UTF-8")
        auth = Path(os.environ.get("XAUTHORITY") or Path.home()/".Xauthority")
        if auth.is_file():
            args += ["--ro-bind",str(auth),"/run/Xauthority"]
            env["XAUTHORITY"]="/run/Xauthority"
        for k,v in env.items():
            args += ["--setenv",k,v]
        args += ["/usr/bin/dbus-run-session","--","/usr/bin/env","LD_LIBRARY_PATH="+APP,
                 APP+"/com.huawei.pcmanager","--ozone-platform=x11"]
        print("仅预览界面，不运行 xcservice，不联网。首次显示请等约 20 秒。可按 Ctrl+C 退出。",flush=True)
        proc = subprocess.Popen(args)
        try:
            return proc.wait()
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
def _stop(signum, frame):
    raise KeyboardInterrupt

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _stop)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        sys.exit(str(e))
