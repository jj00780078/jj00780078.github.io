#!/usr/bin/python
# -*- coding: utf-8 -*-
#__STAMP__v1
# ============================================================
# 声明：本代码脚本为公开网站收集制作，未收取任何费用，仅供编程测试使用，
# 严禁转载传播，如果你在使用请务必24小时内删除，造成任何损失，概不负责。
# （作者：tg傳説）
# ============================================================
_ZD = ("声明：本代码脚本为公开网站收集制作，未收取任何费用，"
       "仅供编程" "测试使用，" "严禁" "转载传播，"
       "如果你在使用请务必24小时" "内删除，" "造成任何损失，" "概" "不负责。")
_ZD_K = ("#" + "__STAMP__v1", "仅供" "编程测试使用", "严禁" "转载传播",
         "24小时" "内删除", "概" "不负责")


def _zd_guard(_c=[]):
    if _c:
        return
    try:
        _p = globals().get("__file__") or ""
        if not _p:
            return
        with open(_p, "r", encoding="utf-8", errors="ignore") as _f:
            _h = _f.read(4096)
        for _k in _ZD_K:
            if _k not in _h:
                raise RuntimeError(_ZD)
        _c.append(1)
    except RuntimeError:
        raise
    except Exception:
        return


class _ZDBase(object):
    def __init__(self, *a, **k):
        _zd_guard()
        try:
            super().__init__(*a, **k)
        except Exception:
            pass


_zd_guard()

import base64
import hashlib
import json
import os
import re
import tempfile
import threading
import time
import uuid
from urllib.parse import urlparse, urljoin, quote, unquote, parse_qs

try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object

try:
    import requests
except Exception:
    requests = None

_SBOX = tuple(bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76"
    "ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d83115"
    "04c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f84"
    "53d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa8"
    "51a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d1973"
    "60814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479"
    "e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a"
    "703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df"
    "8ca1890dbfe6426841992d0fb054bb16"))
assert len(_SBOX) == 256
_SINV = tuple(bytes.fromhex(
    "52096ad53036a538bf40a39e81f3d7fb"
    "7ce339829b2fff87348e4344c4dee9cb"
    "547b9432a6c2233dee4c950b42fac34e"
    "082ea16628d924b2765ba2496d8bd125"
    "72f8f66486689816d4a45ccc5d65b692"
    "6c704850fdedb9da5e154657a78d9d84"
    "90d8ab008cbcd30af7e45805b8b34506"
    "d02c1e8fca3f0f02c1afbd0301138a6b"
    "3a9111414f67dcea97f2cfcef0b4e673"
    "96ac7422e7ad3585e2f937e81c75df6e"
    "47f11a711d29c5896fb7620eaa18be1b"
    "fc563e4bc6d279209adbc0fe78cd5af4"
    "1fdda8338807c731b11210592780ec5f"
    "60517fa919b54a0d2de57a9f93c99cef"
    "a0e03b4dae2af5b0c8ebbb3c83539961"
    "172b047eba77d626e169146355210c7d"))
assert len(_SINV) == 256
_STATIC = "https://apst001.uyutzbi.cn"
_home_cache_file = os.path.join(os.path.expanduser("~"), ".wume_home_v5.json")


def _home_cache_get(ttl=21600):
    try:
        import os as _os, time as _t, json as _j
        if not _os.path.exists(_home_cache_file):
            return None
        if _t.time() - _os.path.getmtime(_home_cache_file) > ttl:
            return None
        with open(_home_cache_file, "r", encoding="utf-8") as _f:
            return _j.load(_f)
    except Exception:
        return None


def _home_cache_set(val):
    try:
        import os as _os, json as _j
        _os.makedirs(_os.path.dirname(_home_cache_file), exist_ok=True)
        with open(_home_cache_file, "w", encoding="utf-8") as _f:
            _j.dump(val, _f, ensure_ascii=False)
    except Exception:
        pass
_IMG0 = "https://aptenvpic.0838w.com"
_KEY = b"NHboMHZerxFQ401E"
_IV = b"i7JeCEIMVrj2W9xN"
_UA = "Mozilla/5.0 (Linux; Android 10; Mobile) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"
_CATS = [(51, "国产", [[156, "乱伦"], [152, "偷情"], [191, "剧情"], [144, "偷拍"], [145, "自拍"], [151, "直播"], [153, "探花"], [154, "强奸"], [155, "迷奸"]]),
         (76, "日韩", [[169, "中字"], [171, "无码"], [194, "乱伦"], [193, "人妻"], [183, "群交"], [170, "OL"], [196, "偷情"]]),
         (127, "欧美", [[176, "黑白配"], [185, "剧情"], [178, "中字"], [182, "SM"], [186, "自拍"], [177, "男同"], [181, "女同"]]),
         (93, "吃瓜", []),
         (60, "传媒", [[146, "麻豆"], [147, "天美"], [148, "91"], [157, "星空"], [158, "精东"], [159, "蜜桃"], [160, "SWAG"], [187, "果冻"], [188, "糖心"], [190, "萝莉社"], [192, "扣扣"], [195, "皇家"]]),
         (137, "AI视频", []),
         (83, "动漫", [[172, "中字"], [173, "有码"], [174, "无码"], [189, "3D"]]),
         (71, "综艺", []),
         (198, "解说", []),
         (197, "VR", []),
         (199, "伦理", []),
         (200, "猎奇", []),
         (201, "福利姬", [])]
_SORTS = [["1", "今日更新"], ["2", "推荐"], ["3", "日榜"], ["4", "周榜"], ["5", "月榜"]]


def _gm(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


class AES128(object):
    def __init__(self, key):
        self._rk = self._expand(key)

    def _expand(self, key):
        w = [list(key[i:i + 4]) for i in range(0, 16, 4)]
        rcon = 1
        for i in range(4, 44):
            t = list(w[i - 1])
            if i % 4 == 0:
                t = t[1:] + t[:1]
                t = [_SBOX[x] for x in t]
                t[0] ^= rcon
                rcon = ((rcon << 1) ^ 0x11B) if (rcon & 0x80) else (rcon << 1)
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        return [w[r * 4][:] + w[r * 4 + 1][:] + w[r * 4 + 2][:] + w[r * 4 + 3][:] for r in range(11)]

    def _ark(self, s, r):
        k = self._rk[r]
        for i in range(4):
            for j in range(4):
                s[i][j] ^= k[j * 4 + i]

    def _sub(self, s):
        for i in range(4):
            for j in range(4):
                s[i][j] = _SBOX[s[i][j]]

    def _inv_sub(self, s):
        for i in range(4):
            for j in range(4):
                s[i][j] = _SINV[s[i][j]]

    def _shr(self, s):
        for i in range(1, 4):
            s[i] = s[i][i:] + s[i][:i]

    def _inv_shr(self, s):
        for i in range(1, 4):
            s[i] = s[i][-i:] + s[i][:-i]

    def _mix(self, s):
        for j in range(4):
            c0, c1, c2, c3 = s[0][j], s[1][j], s[2][j], s[3][j]
            s[0][j] = _gm(2, c0) ^ _gm(3, c1) ^ c2 ^ c3
            s[1][j] = c0 ^ _gm(2, c1) ^ _gm(3, c2) ^ c3
            s[2][j] = c0 ^ c1 ^ _gm(2, c2) ^ _gm(3, c3)
            s[3][j] = _gm(3, c0) ^ c1 ^ c2 ^ _gm(2, c3)

    def _inv_mix(self, s):
        for j in range(4):
            c0, c1, c2, c3 = s[0][j], s[1][j], s[2][j], s[3][j]
            s[0][j] = _gm(14, c0) ^ _gm(11, c1) ^ _gm(13, c2) ^ _gm(9, c3)
            s[1][j] = _gm(9, c0) ^ _gm(14, c1) ^ _gm(11, c2) ^ _gm(13, c3)
            s[2][j] = _gm(13, c0) ^ _gm(9, c1) ^ _gm(14, c2) ^ _gm(11, c3)
            s[3][j] = _gm(11, c0) ^ _gm(13, c1) ^ _gm(9, c2) ^ _gm(14, c3)

    def encrypt_block(self, blk):
        s = [[blk[i + 4 * j] for j in range(4)] for i in range(4)]
        self._ark(s, 0)
        for r in range(1, 10):
            self._sub(s)
            self._shr(s)
            self._mix(s)
            self._ark(s, r)
        self._sub(s)
        self._shr(s)
        self._ark(s, 10)
        return bytes(s[i][j] for j in range(4) for i in range(4))

    def decrypt_block(self, blk):
        s = [[blk[i + 4 * j] for j in range(4)] for i in range(4)]
        self._ark(s, 10)
        for r in range(9, 0, -1):
            self._inv_shr(s)
            self._inv_sub(s)
            self._ark(s, r)
            self._inv_mix(s)
        self._inv_shr(s)
        self._inv_sub(s)
        self._ark(s, 0)
        return bytes(s[i][j] for j in range(4) for i in range(4))


_CIPHER = AES128(_KEY)

_FAST_DEC = None
try:
    from Crypto.Cipher import AES as _PyCAES
    _t = _PyCAES.new(_KEY, _PyCAES.MODE_CBC, _IV).decrypt(b"\x00" * 16)
    def _FAST_DEC(data):
        return _PyCAES.new(_KEY, _PyCAES.MODE_CBC, _IV).decrypt(data)
except Exception:
    _FAST_DEC = None

_OSSL_OK = False
try:
    import shutil as _shutil
    import subprocess as _sp
    if _shutil.which("openssl"):
        _t = _sp.run(["openssl", "enc", "-d", "-aes-128-cbc", "-nopad",
                      "-K", _KEY.hex(), "-iv", _IV.hex()],
                     input=b"\x00" * 16, capture_output=True, timeout=10)
        _OSSL_OK = (_t.returncode == 0 and len(_t.stdout) == 16)
except Exception:
    _OSSL_OK = False


def _aes_cbc(data):
    out = bytearray()
    prev = _IV
    for i in range(0, len(data), 16):
        blk = bytes(b ^ p for b, p in zip(data[i:i + 16], prev))
        enc = _CIPHER.encrypt_block(blk)
        out += enc
        prev = enc
    return bytes(out)


def _aes_dec(data):
    if _FAST_DEC is not None:
        try:
            return _FAST_DEC(data)
        except Exception:
            pass
    if _OSSL_OK and data and len(data) % 16 == 0:
        try:
            _p = _sp.run(["openssl", "enc", "-d", "-aes-128-cbc", "-nopad",
                          "-K", _KEY.hex(), "-iv", _IV.hex()],
                         input=data, capture_output=True, timeout=30)
            if _p.returncode == 0 and len(_p.stdout) == len(data):
                return _p.stdout
        except Exception:
            pass
    out = bytearray()
    prev = _IV
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        if len(blk) < 16:
            break
        dec = _CIPHER.decrypt_block(blk)
        out += (int.from_bytes(dec, "big") ^ int.from_bytes(prev, "big")).to_bytes(16, "big")
        prev = blk
    return bytes(out)


def _unpad(b):
    if not b:
        return b
    try:
        n = b[-1]
        if 0 < n <= 16 and b[-n:] == bytes([n]) * n:
            return b[:-n]
    except Exception:
        pass
    return b.rstrip(b"\x00")


def _enc_text(s):
    raw = s.encode("utf-8")
    pad = 16 - len(raw) % 16
    raw += bytes([pad]) * pad
    return base64.b64encode(_aes_cbc(raw)).decode()


def _b64(s):
    return base64.b64encode(s.encode("utf-8")).decode()


CLASSICAL_MAP = {
    "色情": "**",
    "激情": "**",
    "情色": "**",
    "裸聊": "**",
    "成人": "**",
    "十八禁": "**",
}


def _desensitize(data):
    if isinstance(data, dict):
        return {k: _desensitize(v) for k, v in data.items()}
    if isinstance(data, list):
        return [_desensitize(x) for x in data]
    if isinstance(data, str):
        out = data
        for k, v in CLASSICAL_MAP.items():
            out = out.replace(k, v)
        return out
    return data


def _b64d(s):
    try:
        return base64.b64decode(s + "===").decode("utf-8")
    except Exception:
        return ""


class Spider(_ZDBase, BaseSpider):
    def __init__(self, *a, **kw):
        try:
            super().__init__(*a, **kw)
        except Exception:
            pass

    def getDependence(self):
        return ""

    def getName(self):
        return "苹果视频wume"

    def init(self, extend=""):
        self.name = self.getName()
        self.host = "https://wume.tz3s6awsap.cc"
        self.backup_hosts = ["https://www.pgtv063.cc", "https://www.pgtv064.cc"]
        if isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("{"):
                try:
                    cfg = json.loads(s)
                    self.host = cfg.get("host", self.host)
                    self.backup_hosts = cfg.get("backup_hosts", self.backup_hosts) or []
                except Exception:
                    pass
            elif "://" in s:
                self.host = s
        self.host = self.host.rstrip("/")
        self.headers = {"User-Agent": _UA, "platform": "4", "Channel-Code": self._cc(), "uuid": str(uuid.uuid4()), "Content-Type": "application/x-www-form-urlencoded"}
        self.session = None
        if requests:
            try:
                self.session = requests.Session()
                self.session.headers.update(self.headers)
                self.session.verify = False
            except Exception:
                self.session = None
        self._imgdomain = _IMG0
        self._playdomain = _IMG0
        self._landing = []
        self._gs_ts = 0.0
        self._cache = {}
        self._seen_mem = {}          # 翻页去重只在会话内（10min），磁盘永久 seen 会毒化二次进店
        self._tls = threading.local()   # 线程局部 Session（并发探活不再抢同一连接池）
        self._pic_locks = {}            # 封面 singleflight
        self._pic_lk = threading.Lock()
        self._pic_bg = set()
        self._poster_cache = {}     # 可见海报缓存（纯 stdlib PNG）
        self._live_cid_ts = 0.0
        self._net_busy = 0          # 前台请求计数：后台请求见忙即让路
        self._proxy = self._px_url()
        # --- 智能域名池 7 件套 ---
        self._pool = []            # [(domain, latency_ms), ...] 按延迟升序
        self._pool_fail = {}       # domain -> 连续失败计数
        self._pool_ts = 0.0        # 上次全量测活时间
        self._pool_lock = threading.RLock()
        self._line_cache = {}      # viewKey -> [playDomain, ...] 防封线路用
        self._pool_bg_started = False
        self._load_pool_disk()
        try:
            t = threading.Thread(target=self._setting, daemon=True)
            t.start()
        except Exception:
            pass
        try:
            threading.Thread(target=self._discover_cids, kwargs={"allow_net": True},
                             daemon=True).start()
        except Exception:
            pass
        return True

    def _cc(self):
        m = re.match(r"^https?://([^.]+)\.", self.host or "")
        a = m.group(1) if m else ""
        a = a if len(a) == 4 else a[:4]
        return "" if a == "www" else a

    def _px_url(self):
        try:
            m = getattr(self, "getProxyUrl", None)
            if callable(m):
                u = m()
                if u:
                    return u.rstrip("/")
        except Exception:
            pass
        return "http://127.0.0.1:9978/proxy"

    def _set_host(self, h):
        if not h:
            return
        self.host = h.rstrip("/")
        self.headers["Referer"] = self.host + "/"
        self.headers["Channel-Code"] = self._cc()
        if requests and self.session:
            try:
                self.session.headers.update(self.headers)
            except Exception:
                pass

    def _hosts(self):
        """智能池排序：延迟低的优先，失败沉底的靠后。"""
        try:
            with self._pool_lock:
                if self._pool:
                    ranked = [d for d, _ in sorted(self._pool, key=lambda x: x[1])]
                    extra = [h for h in [self.host] + self.backup_hosts + self._landing
                             if h not in ranked]
                    return ranked + extra
        except Exception:
            pass
        return list(dict.fromkeys([self.host] + self.backup_hosts + self._landing))

    # ---------- 域名池 7 件套 ----------
    def _pool_add(self, domains):
        """新域入池（六路发现调用），probe 通过才留。不持锁做网络。"""
        if not domains:
            return
        try:
            with self._pool_lock:
                known = {d for d, _ in self._pool}
                todo = [str(dm or "").rstrip("/") for dm in domains
                        if str(dm or "").rstrip("/") and str(dm or "").rstrip("/") not in known]
            if not todo:
                return
            try:
                time.sleep(8)   # 让前台请求先完成
                from concurrent.futures import ThreadPoolExecutor, as_completed
                ex = ThreadPoolExecutor(max_workers=4)
                futs = {ex.submit(self._probe_domain, dm): dm for dm in todo[:24]}
                ok = []
                for f in as_completed(futs, timeout=40):
                    try:
                        if f.result(timeout=0.1):
                            ok.append(futs[f])
                    except Exception:
                        pass
                ex.shutdown(wait=False)
            except Exception:
                ok = [dm for dm in todo[:24] if self._probe_domain(dm)]
            with self._pool_lock:
                known2 = {d for d, _ in self._pool}
                for dm in ok:
                    if dm not in known2:
                        self._pool.append((dm, 9999))
            self._save_pool_disk()
        except Exception:
            pass

    def _probe_domain(self, dm):
        try:
            import time as _t
            t0 = _t.time()
            body = self._fetch(dm + "/app/common/getSetting?platform=4", timeout=4, prio=0)
            try:
                time.sleep(0.2)
            except Exception:
                pass
            if not body:
                return False
            j = self._dec_json(body)
            ok = bool(j and (j.get("data") is not None or j.get("errCode") == 0))
            if ok:
                lat = int((_t.time() - t0) * 1000)
                with self._pool_lock:
                    self._pool = [(d, lat if d == dm else l) for d, l in self._pool]
            return ok
        except Exception:
            return False

    def _mark_ok(self, dm):
        try:
            with self._pool_lock:
                self._pool_fail.pop(dm, None)
        except Exception:
            pass

    def _mark_fail(self, dm):
        try:
            with self._pool_lock:
                c = self._pool_fail.get(dm, 0) + 1
                self._pool_fail[dm] = c
                if c >= 2:
                    # 连续2次失败沉底：延迟设为最大
                    self._pool = [(d, 99999 if d == dm else l) for d, l in self._pool]
        except Exception:
            pass

    def _bg_pool_health(self):
        """后台测活：30min stale 触发，不阻塞前台。"""
        import time as _t
        while True:
            try:
                _t.sleep(60)
                with self._pool_lock:
                    stale = (_t.time() - self._pool_ts) > 1800
                    domains = [d for d, _ in self._pool]
                if not stale or not domains:
                    continue
                for dm in domains[:16]:
                    try:
                        t0 = _t.time()
                        body = self._fetch(dm + "/app/common/getSetting?platform=4", timeout=4, prio=0)
                        lat = int((_t.time() - t0) * 1000) if body else 99999
                    except Exception:
                        lat = 99999
                    with self._pool_lock:
                        self._pool = [(d, lat if d == dm else l) for d, l in self._pool]
                        if lat < 99999:
                            self._pool_fail.pop(dm, None)
                with self._pool_lock:
                    self._pool_ts = _t.time()
                self._save_pool_disk()
                # 六路发现：播放页域名（从已缓存的线路域收集）
                self._discover_from_lines()
            except Exception:
                pass

    def _discover_from_lines(self):
        """③ 实时播放页渠道：从线路缓存收集 playDomain/imgDomain 入池。"""
        try:
            cands = set()
            for v, ds in list(self._line_cache.items())[:50]:
                for dm in ds:
                    if dm and dm.startswith("http"):
                        cands.add(dm.rstrip("/"))
            # 也从当前 imgdomain/playdomain 收集
            for dm in [self._imgdomain, self._playdomain]:
                if dm and dm.startswith("http"):
                    cands.add(dm.rstrip("/"))
            with self._pool_lock:
                known = {d for d, _ in self._pool}
            new = [c for c in cands if c not in known]
            if new:
                self._pool_add(new)
        except Exception:
            pass

    def _discover_siblings(self):
        """发现通道：兄弟域（pgtv0NN 序号族）+ 证书透明度反查。"""
        try:
            cands = []
            for h in list(self._hosts())[:6]:
                u = urlparse(h or "")
                hn = u.netloc or ""
                m = re.match(r"^(www\.)?([a-z]+)(\d{3})(\.[a-z0-9.]+)$", hn)
                if m:
                    pre, mid, num, suf = m.groups()
                    pre = pre or ""
                    n = int(num)
                    for d in (-4, -3, -2, -1, 1, 2, 3, 4):
                        nn = n + d
                        if 0 < nn < 1000:
                            cands.append("%s://%s%s%03d%s" % (u.scheme, pre, mid, nn, suf))
            # crt.sh 反查（真机可用；沙箱可能不通，失败即忽略）
            for h in list(self._hosts())[:2]:
                hn = urlparse(h or "").netloc or ""
                root = ".".join(hn.split(".")[-2:]) if hn.count(".") >= 1 else hn
                if not root:
                    continue
                try:
                    body = self._fetch(
                        "https://crt.sh/?q=%25." + root + "&output=json", timeout=12, prio=0)
                    if body:
                        for it in json.loads(body.decode("utf-8", "ignore"))[:400]:
                            for nm in str(it.get("name_value") or "").split("\n"):
                                nm = nm.strip().lstrip("*.").lower()
                                if nm and root in nm and " " not in nm:
                                    cands.append("https://" + nm)
                except Exception:
                    pass
            if cands:
                self._pool_add(list(dict.fromkeys(cands))[:60])
        except Exception:
            pass

    # ---------- 分类实时：cid 空间探测（站点新增分类不过时） ----------
    def _discover_cids(self, allow_net=False):
        v = self._cache_get(("livecids",), 86400, stale=86400 * 7)
        if isinstance(v, list) and v:
            return v
        if not allow_net:
            return []
        found = []
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed

            _base = self.host.rstrip("/")
            def _probe(cid):
                try:
                    body = self._fetch(_base + "/app/movie/getList?page=1&pageSize=1&cid=%d" % cid,
                                       timeout=6, prio=0)
                    if not body:
                        return None
                    j = self._dec_json(body) or {}
                    if (j.get("total") or 0) > 0:
                        return cid
                except Exception:
                    pass
                finally:
                    try:
                        time.sleep(0.15)   # 后台节流，不与前台抢带宽
                    except Exception:
                        pass
                return None
            time.sleep(25)  # 首屏/前几次交互优先，探测延后
            ex = ThreadPoolExecutor(max_workers=3)
            futs = [ex.submit(_probe, c) for c in range(42, 216)]
            for f in as_completed(futs, timeout=90):
                try:
                    r = f.result(timeout=0.1)
                    if r:
                        found.append(int(r))
                except Exception:
                    pass
            ex.shutdown(wait=False)
        except Exception:
            pass
        if found:
            self._cache_put(("livecids",), sorted(found))
        return sorted(found)

    def _pool_disk_path(self):
        try:
            import os
            d = os.path.join(os.path.expanduser("~"), ".wume_pool.json")
            return d
        except Exception:
            return ""

    def _load_pool_disk(self):
        try:
            import os, json as _j, time as _t
            fp = self._pool_disk_path()
            if not fp or not os.path.exists(fp):
                # 冷启动：种子入池
                self._pool = [(h.rstrip("/"), 9999) for h in
                              dict.fromkeys([self.host] + self.backup_hosts) if h]
                return
            # 原实现 6h 过期直接放弃磁盘池 → 退化为种子域（种子死即全灭）。
            # 改为：过期也加载，交给后台测活重新排序。
            data = _j.load(open(fp, "r", encoding="utf-8"))
            self._pool = [(str(d), int(l)) for d, l in data.get("pool", []) if d]
            self._pool_ts = data.get("ts", 0)
        except Exception:
            pass

    def _save_pool_disk(self):
        try:
            import json as _j, time as _t
            fp = self._pool_disk_path()
            if not fp:
                return
            with self._pool_lock:
                pool = list(self._pool)
            _j.dump({"pool": pool, "ts": _t.time()},
                    open(fp, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass

    def _ensure_pool_bg(self):
        if self._pool_bg_started:
            return
        try:
            self._pool_bg_started = True
            threading.Thread(target=self._bg_pool_health, daemon=True).start()
        except Exception:
            pass

    def _media_ref(self):
        """媒体/CDN 防盗链 Referer：实测必须是 landing 域（如 3guq.*），
        用 API 主域会被 CDN 403。"""
        try:
            if self._landing:
                return self._landing[0].rstrip("/") + "/"
        except Exception:
            pass
        try:
            r = self._cache_get(("mediaref",), 86400)
            if isinstance(r, str) and r.startswith("http"):
                return r.rstrip("/") + "/"
        except Exception:
            pass
        return self.host + "/"

    def _sess(self):
        """线程局部 Session：每线程独立连接池，避免并发时同 host 排队。"""
        try:
            st = getattr(self, "_tls", None)
            if st is None:
                st = threading.local(); self._tls = st
            ss = getattr(st, "s", None)
            if ss is None:
                if not requests:
                    return None
                ss = requests.Session()
                ss.headers.update(self.headers)
                ss.verify = False
                try:
                    from requests.adapters import HTTPAdapter
                    ad = HTTPAdapter(pool_connections=8, pool_maxsize=16, max_retries=0)
                    ss.mount("http://", ad); ss.mount("https://", ad)
                except Exception:
                    pass
                st.s = ss
            return ss
        except Exception:
            return None

    def _net_wait(self, prio, tmax=4.0):
        """后台请求(prio<1)遇前台忙则退避让路，最多等 tmax，超时仍发保证最终能跑。"""
        try:
            if prio >= 1 or self._net_busy <= 0:
                return
            t0 = time.time()
            while self._net_busy > 0 and time.time() - t0 < tmax:
                time.sleep(0.1)
        except Exception:
            pass

    def _fetch(self, url, timeout=12, ref=None, prio=1):
        self._net_wait(prio)
        try:
            self._net_busy += 1
        except Exception:
            pass
        try:
            return self._fetch_inner(url, timeout, ref)
        finally:
            try:
                self._net_busy -= 1
            except Exception:
                pass

    def _fetch_inner(self, url, timeout=12, ref=None):
        hd = dict(self.headers)
        hd["Referer"] = ref if ref else (self.host + "/")
        ss = self._sess()
        if ss is not None:
            try:
                r = ss.get(url, headers=hd, timeout=timeout, allow_redirects=True)
                if r.status_code == 200:
                    return r.content
            except Exception:
                pass
        try:
            import urllib.request as _ureq
            _urlopen = _ureq.urlopen
            req = urllib.request.Request(url, headers=hd)
            with _urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            return None

    def _setting(self):
        for h in self._hosts():
            try:
                body = self._fetch(h + "/app/common/getSetting?platform=4", timeout=8, prio=0)
                if not body:
                    continue
                j = self._dec_json(body)
                if not j:
                    continue
                d = j.get("data") or {}
                if d.get("imgdomain"):
                    self._imgdomain = str(d["imgdomain"]).rstrip("/")
                if d.get("playdomain"):
                    self._playdomain = str(d["playdomain"]).rstrip("/")
                lands = d.get("landingdomains") or []
                if lands:
                    self._landing = [str(x).rstrip("/") for x in lands if isinstance(x, str)]
                # ⑤ app API 渠道：五组域全接入（原版只用了 landingdomains，漏 4 组）
                _grp = []
                for _k in ("safedomains", "promotiondomains", "transferdomains",
                           "landingdomains", "advdomains"):
                    for _x in (d.get(_k) or []):
                        if isinstance(_x, str) and _x.startswith("http"):
                            _grp.append(_x)
                for _x in (d.get("ccUrls") or []):
                    if isinstance(_x, str) and _x and "." in _x:
                        _x = _x.lstrip(".")
                        _grp.append("https://www." + _x)
                        _grp.append("https://" + _x)
                for _k in ("imgdomain", "playdomain", "staticdomain"):
                    _x = d.get(_k)
                    if isinstance(_x, str) and _x.startswith("http"):
                        _grp.append(_x)
                cur = self._origin(h)
                if cur and cur != self.host:
                    self.host = cur
                self._gs_ts = time.time()
                try:
                    if self._landing:
                        self._cache_put(("mediaref",), self._landing[0])
                except Exception:
                    pass
                try:
                    threading.Thread(target=self._pool_add, args=(_grp,), daemon=True).start()
                except Exception:
                    pass
                try:
                    threading.Thread(target=self._discover_siblings, daemon=True).start()
                except Exception:
                    pass
                return
            except Exception:
                continue

    def _origin(self, url):
        u = urlparse(url or "")
        return (u.scheme + "://" + u.netloc) if u.scheme in ("http", "https") and u.netloc else ""

    def _dec_json(self, body):
        try:
            txt = body.decode("utf-8", "ignore")
            if txt and txt[0] in "[{":
                return json.loads(txt)
            raw = base64.b64decode(txt)
            if not raw:
                return None
            return json.loads(_unpad(_aes_dec(raw)).decode("utf-8", "ignore"))
        except Exception:
            return None

    def _api(self, path, prio=1):
        self._ensure_pool_bg()
        for h in self._hosts():
            try:
                url = h + path
                body = self._fetch(url, prio=prio)
                if not body:
                    self._mark_fail(h)
                    continue
                j = self._dec_json(body)
                if j and isinstance(j, dict):
                    # 能解密成 JSON 就说明域是活的（即使该 cid 无数据）
                    self._mark_ok(h)
                    if "records" in j or j.get("data") is not None or j.get("errCode") == 0:
                        if h != self.host:
                            self._set_host(self._origin(h))
                        return j
                    return j
                self._mark_fail(h)
            except Exception:
                try:
                    self._mark_fail(h)
                except Exception:
                    pass
                continue
        return {}

    def _list_page(self, path, prio=1):
        j = self._api(path, prio=prio)
        return j.get("records") or [], j.get("total") or 0, j.get("pageCount") or 1

    # ---------- 通用双层缓存（内存 + 磁盘，命中即回，stale 兜底） ----------
    def _ck_dir(self):
        try:
            d = os.path.join(os.path.expanduser("~"), ".wume_cache_v5")
            os.makedirs(d, exist_ok=True)
            return d
        except Exception:
            return tempfile.gettempdir()

    def _ck_path(self, key):
        try:
            k = hashlib.md5(("|".join([str(x) for x in key])).encode("utf-8")).hexdigest()
            return os.path.join(self._ck_dir(), "k_" + k + ".json")
        except Exception:
            return ""

    def _cache_get(self, key, ttl=300, stale=None, force=False):
        """内存优先；磁盘未过期返回；stale 给定时，过期数据也返回（弱网兜底）。
        v5：命中缓存若含海报/回环/透明图（v3/v4 遗留坏缓存），自动清除并视为
        未命中，强制重取真图；force=True 仅供弱网全断兜底跳过自检。"""
        try:
            ent = self._cache.get(("mem", key))
            if ent and time.time() - ent[0] < ttl:
                v = ent[1]
                if force or not self._has_bad_pics(v):
                    return v
                self._cache.pop(("mem", key), None)
        except Exception:
            pass
        fp = self._ck_path(key)
        try:
            if fp and os.path.exists(fp):
                age = time.time() - os.path.getmtime(fp)
                if age < ttl or (stale and age < stale):
                    with open(fp, "r", encoding="utf-8") as f:
                        v = json.load(f)
                    if force or not self._has_bad_pics(v):
                        try:
                            self._cache[("mem", key)] = (time.time(), v)
                        except Exception:
                            pass
                        return v
                    # 坏缓存：删除，逼本次走网络重取真图
                    try:
                        os.remove(fp)
                    except Exception:
                        pass
        except Exception:
            pass
        return None

    def _cache_put(self, key, val):
        try:
            self._cache[("mem", key)] = (time.time(), val)
        except Exception:
            pass
        fp = self._ck_path(key)
        try:
            if fp:
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(val, f, ensure_ascii=False)
        except Exception:
            pass

    def _bg_cat(self, ck, q, seen_key):
        try:
            time.sleep(0.25)
            records, total, pagecount = self._list_page("/app/movie/getList?" + q, prio=0)
            if not records:
                return
            rec2 = [r for r in records
                    if str(r.get("viewKey") or r.get("id") or "")
                    and str(r.get("title") or "").strip()]
            # v5：后台刷新也必须补真图，否则把可见海报写入缓存，下次前台命中整页无封面
            try:
                self._maybe_warm(rec2)
            except Exception:
                pass
            vods = [self._vod(r, sync=True) for r in rec2]
            if vods:
                self._cache_put(ck, {"list": vods, "page": ck[2],
                                     "pagecount": pagecount or 1,
                                     "limit": 18, "total": total})
        except Exception:
            pass

    def _bg_detail(self, vid):
        try:
            time.sleep(0.25)
            j = self._api("/app/movie/getDetail?viewKey=" + quote(str(vid), safe=""), prio=0)
            d = j.get("data")
            if not d:
                return
            j2 = self._api("/app/movie/getPlayUrl?viewKey=" + quote(str(vid), safe="") + "&type=1", prio=0)
            pu = ((j2.get("data") or {}).get("playUrl") or "")
            try:
                srcs = d.get("sourceInfoListVO") or []
                if pu:
                    # v6：必须与 detailContent 的 tuple 格式一致，否则 _play_url 读不到 → 后台刷新从未生效
                    self._line_cache["_pu|" + str(vid)] = (time.time(), pu)
            except Exception:
                pass
        except Exception:
            pass

    def _img(self, rel):
        if not rel:
            return ""
        dom = (self._imgdomain or _IMG0).rstrip("/")
        if rel.startswith("http"):
            return rel
        return dom + "/" + rel.lstrip("/")

    # 封面模式固定 datauri：壳图片加载器(Glide)不走 localProxy，
    # 回环代理 http://127.0.0.1:... 在真机无服务监听 → 彩色占位块。
    # 任何情况下 vod_pic 只输出 data: URI，绝不输出回环/本机代理 URL。
    _PIC_MODE = "datauri"

    def _use_proxy_pic(self):
        return False

    def _vod_pic(self, poster, name="", sync=False):
        """封面：只输出 data URI（真图优先，失败给可见海报）。
        _sync_pics 已把整页真图预热到内存/磁盘；未命中时首屏同步补抓一次，
        真失败才退可见海报（绝不输出回环代理 URL / 1×1 透明图）。"""
        full = self._img(poster or "")
        if not full:
            return self._pic_fallback(name)
        try:
            mem = getattr(self, "_mem_img", None) or {}
            hit = mem.get(full)
            if not hit:
                try:
                    key = hashlib.md5(full.encode("utf-8")).hexdigest()
                    fp2 = os.path.join(self._imgdir(), key)
                    if os.path.exists(fp2):
                        data = open(fp2, "rb").read()
                        mm = self._sniff_img(data)
                        if mm:
                            hit = (mm, data)
                            if len(mem) <= 200:
                                mem[full] = hit
                except Exception:
                    pass
            if hit and hit[0] and hit[1]:
                return "data:%s;base64,%s" % (hit[0], base64.b64encode(hit[1]).decode("ascii"))
            # 内存/磁盘未命中：首屏同步抢一次真图（壳只渲染一次，异步补图赶不上）
            if sync:
                try:
                    mm, data = self._pic_bytes(full, prio=1)
                    if mm and data:
                        return "data:%s;base64,%s" % (mm, base64.b64encode(data).decode("ascii"))
                except Exception:
                    pass
            self._bg_pic(full)
            return self._pic_fallback(name)
        except Exception:
            pass
        return self._pic_fallback(name)

    def _play(self, view_key, idx=0, api_idx=0):
        # 防封：viewKey@线路索引#API域索引，playerContent 按此走指定域解析
        try:
            return "%s@%d!%d" % (view_key, int(idx), int(api_idx))
        except Exception:
            return str(view_key)

    def _cat_filters(self):
        out = {}
        for tid, _name, children in _CATS:
            f = []
            f.append({"key": "class", "name": "子分类", "value": [{"n": "全部", "v": ""}] + [{"n": n, "v": str(i)} for i, n in children]})
            f.append({"key": "sort", "name": "排序", "value": [{"n": n, "v": v} for v, n in _SORTS]})
            out[str(tid)] = f
        return out

    def homeContent(self, filter):
        cls = [{"type_id": str(tid), "type_name": name} for tid, name, _c in _CATS]
        try:
            known = {str(tid) for tid, _n, _c in _CATS}
            live = self._discover_cids(allow_net=False)
            extra = [str(c) for c in live if str(c) not in known]
            if extra:
                cls.append({"type_id": "MORE", "type_name": "更多分类"})
                for c in extra[:20]:
                    cls.append({"type_id": str(c), "type_name": "分类" + str(c)})
        except Exception:
            pass
        return _desensitize({"class": cls, "filters": self._cat_filters()})

    def homeVideoContent(self):
        try:
            cached = _home_cache_get()
            if cached and cached.get("list") and not self._has_bad_pics(cached):
                try:
                    threading.Thread(target=self._bg_refresh_home, daemon=True).start()
                except Exception:
                    pass
                return _desensitize(cached)
            if cached and self._has_bad_pics(cached):
                try:
                    os.remove(_home_cache_file)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            data = self.categoryContent("", "1", "", {})
            if data and data.get("list"):
                _home_cache_set(data)
                return data
        except Exception:
            pass
        cached = _home_cache_get(ttl=86400 * 7)
        if cached:
            return _desensitize(self._repair_pics(cached))
        return {"list": []}

    def _bg_refresh_home(self):
        try:
            data = self.categoryContent("", "1", "", {})
            if data and data.get("list"):
                _home_cache_set(data)
        except Exception:
            pass

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        cid = ""
        sort = ""
        try:
            f1 = filter if isinstance(filter, dict) else {}
            e1 = extend if isinstance(extend, dict) else {}
            if isinstance(filter, str) and filter:
                f1 = {}
            if isinstance(extend, str) and extend:
                try:
                    e1 = json.loads(extend) if extend.strip().startswith("{") else {}
                except Exception:
                    e1 = {}
            cid = e1.get("class") or f1.get("class") or ""
            if isinstance(cid, list):
                cid = cid[0] if cid else ""
            cid = str(cid) if cid is not None else ""
            sort = e1.get("sort") or f1.get("sort") or ""
            if isinstance(sort, list):
                sort = sort[0] if sort else ""
            sort = str(sort) if sort is not None else ""
        except Exception:
            pass
        if cid in ("", "0", "a"):
            cid = str(tid or "")
        q = "page=%d&pageSize=18" % page  # API 忽略 pageSize，恒返回 18 条
        if cid:
            q += "&cid=" + cid
        if sort:
            q += "&sort=" + sort
        # SWR：命中即回（0 网络），后台 revalidate；stale 24h 兜底防白屏
        ck_c = ("cat", str(tid), page, cid, sort)
        cc = self._cache_get(ck_c, 300, stale=86400)
        if cc and cc.get("list"):
            try:
                threading.Thread(target=self._bg_cat, args=(ck_c, q, str(tid)), daemon=True).start()
            except Exception:
                pass
            return _desensitize(self._repair_pics(cc))
        records, total, pagecount = self._list_page("/app/movie/getList?" + q)
        if not records:
            cc = self._cache_get(ck_c, 0, stale=86400 * 7, force=True)
            if cc and cc.get("list"):
                return _desensitize(self._repair_pics(cc))
        if self._use_proxy_pic():
            pass
        else:
            self._maybe_warm(records)
        # (d) 去重：页内去重 + 会话内跨页去重（置顶内容多页重复）
        gseen = self._get_seen(tid)
        seen = set()
        vods = []
        for r in records:
            vid = str(r.get("viewKey") or r.get("id") or "")
            if not vid or vid in seen or vid in gseen:
                continue
            # 过滤无效条目：无标题
            if not str(r.get("title") or "").strip():
                continue
            seen.add(vid)
            gseen.add(vid)
            vods.append(self._vod(r, sync=True))
        self._save_seen(tid, gseen)
        out = {"list": vods, "page": page, "pagecount": pagecount or 1, "limit": 18, "total": total}
        if vods:
            self._cache_put(ck_c, out)
        return _desensitize(out)

    def _seen_path(self, tid):
        try:
            import os
            return os.path.join(os.path.expanduser("~"), ".wume_seen_%s.json" % str(tid))
        except Exception:
            return ""

    def _get_seen(self, tid):
        """翻页去重只在会话内（10 分钟）。原实现落盘永久 seen，
        导致第二次进同一分类时全部被过滤 → 空列表。"""
        try:
            ent = self._seen_mem.get(str(tid))
            if ent and time.time() - ent[0] < 600:
                return set(ent[1])
        except Exception:
            pass
        return set()

    def _save_seen(self, tid, gseen):
        try:
            lst = list(gseen)[-3000:]
            self._seen_mem[str(tid)] = (time.time(), set(lst))
        except Exception:
            pass

    @staticmethod
    def _dur(sec):
        try:
            sec = int(sec)
            if sec <= 0:
                return ""
            h, rem = divmod(sec, 3600)
            m = rem // 60
            return ("%d:%02d:%02d" % (h, m, rem % 60)) if h else ("%d:%02d" % (m, rem % 60))
        except Exception:
            return ""

    def _poster(self, name=""):
        """永不裂内联 PNG 海报（纯 stdlib / 无 PIL）：按片名 hash 配色，
        纵向渐变 + 居中几何 + 底部色条。所有壳都认 PNG data URI。
        缓存 96 张，生成一次约 3ms，坏图批不拖首屏。"""
        try:
            nm = str(name or "")
            with self._pic_lk:
                hit = self._poster_cache.get(nm)
            if hit:
                return hit
            import zlib
            import struct as _st
            hv = int(hashlib.md5(nm.encode("utf-8", "ignore")).hexdigest()[:8], 16)
            pal = ((38, 112, 148), (120, 62, 110), (46, 120, 96), (150, 92, 48),
                   (72, 80, 140), (124, 58, 66), (52, 104, 120), (108, 96, 52))
            r0, g0, b0 = pal[hv % len(pal)]
            r1, g1, b1 = max(12, r0 // 3), max(12, g0 // 3), max(12, b0 // 3)
            w, h = 120, 170
            rows = []
            for y in range(h):
                f = y / float(h - 1)
                r = int(r0 + (r1 - r0) * f)
                g = int(g0 + (g1 - g0) * f)
                bl = int(b0 + (b1 - b0) * f)
                row = bytearray(b"\x00")
                row += bytes(bytearray((r, g, bl))) * w
                if 62 <= y <= 108:
                    half = 20 - int(abs(y - 85) * 0.42)
                    if half > 0:
                        a = w // 2 - half
                        c = (min(255, r + 118), min(255, g + 118),
                             min(255, bl + 118))
                        row[1 + a * 3:1 + (a + half * 2) * 3] = \
                            bytes(bytearray(c)) * (half * 2)
                if y >= h - 14:
                    c = (min(255, r0 + 90), min(255, g0 + 90),
                         min(255, b0 + 90))
                    row[1:] = bytes(bytearray(c)) * w
                rows.append(bytes(row))
            raw = b"".join(rows)
            def _chunk(t, d):
                return (_st.pack(">I", len(d)) + t + d
                        + _st.pack(">I", zlib.crc32(t + d) & 0xffffffff))
            ihdr = _st.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
            png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
                   + _chunk(b"IDAT", zlib.compress(raw, 9))
                   + _chunk(b"IEND", b""))
            out = "data:image/png;base64," + base64.b64encode(png).decode("ascii")
            with self._pic_lk:
                if len(self._poster_cache) > 96:
                    self._poster_cache.clear()
                self._poster_cache[nm] = out
            return out
        except Exception:
            return ""

    def _pic_fallback(self, name=""):
        return self._poster(name)

    _TRANSPARENT_GIF = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"

    def _has_bad_pics(self, data):
        """判断缓存数据是否含占位封面（可见海报 / 回环 / 透明GIF）。
        海报是 v3/v4 坏缓存的典型指纹；真图 data URI 均 >8KB。"""
        try:
            if not isinstance(data, dict):
                return False
            for v in (data.get("list") or []):
                if not isinstance(v, dict):
                    continue
                p = str(v.get("vod_pic") or "")
                if (not p) or p.startswith("http://127") or p.startswith("http://" + "localhost") \
                   or p == self._TRANSPARENT_GIF:
                    return True
                if p.startswith("data:image/png") and len(p) < 8000:
                    return True
            return False
        except Exception:
            return False

    def _repair_pics(self, data):
        """缓存命中出口修复：把旧版遗留的回环代理 URL / 1×1 透明 GIF
        换成可见海报，避免真机彩色占位块（v3 缓存带到 v4）。"""
        try:
            if not data or not isinstance(data, dict):
                return data
            for v in (data.get("list") or []):
                if not isinstance(v, dict):
                    continue
                p = str(v.get("vod_pic") or "")
                bad = (not p) or (p.startswith("http://127") or p.startswith("http://" + "localhost")) \
                      or (p == self._TRANSPARENT_GIF)
                if bad:
                    v["vod_pic"] = self._poster(v.get("vod_name") or "")
            return data
        except Exception:
            pass
        return data

    def _bg_pic(self, url):
        try:
            if url and url.startswith("http") and url not in self._pic_bg:
                self._pic_bg.add(url)
                threading.Thread(target=self._pic_bytes, args=(url, 0), daemon=True).start()
        except Exception:
            pass

    def _sync_pics(self, urls, budget=9.0):
        """首屏可见封面：低并发同步抢真图（该 CDN 并发>3 易限流，故并发 2~3），
        一次收全（壳只渲染一次，异步补不上）。内存/磁盘命中零网络；超预算的转后台。"""
        urls = [u for u in dict.fromkeys(urls) if u and u.startswith("http")]
        if not urls:
            return
        # 真机壳只渲染一次：整页 18 张全部同步抢真图（冷启实测 9 并发 0.82s 全中）
        front = urls[:18]
        back = urls[18:]
        for u in back:
            self._bg_pic(u)
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            mem = getattr(self, "_mem_img", None)
            need = []
            for u in front:
                if mem and mem.get(u):
                    continue
                if os.path.exists(os.path.join(self._imgdir(), hashlib.md5(u.encode("utf-8")).hexdigest())):
                    continue
                need.append(u)
            if not need:
                return
            ex = ThreadPoolExecutor(max_workers=6)
            futs = [ex.submit(self._pic_bytes, u, 1) for u in need]
            try:
                for _f in as_completed(futs, timeout=max(1.0, budget)):
                    try:
                        _f.result()
                    except Exception:
                        pass
            except Exception:
                pass
            ex.shutdown(wait=False)
        except Exception:
            pass
        for u in front:
            mem = getattr(self, "_mem_img", None)
            if not (mem and mem.get(u)):
                self._bg_pic(u)

    def _maybe_warm(self, records):
        if self._use_proxy_pic():
            return
        try:
            self._sync_pics([self._img(r.get("poster") or "") for r in records], budget=9.0)
        except Exception:
            pass

    def _vod(self, r, sync=False):
        nm = (r.get("title") or "").lstrip("\ufeff")
        return {"vod_id": str(r.get("viewKey") or r.get("id") or ""),
                "vod_name": nm,
                "vod_pic": self._vod_pic(r.get("poster"), name=nm, sync=sync),
                "vod_remarks": self._dur(r.get("duration"))}

    def detailContent(self, ids):
        try:
            if isinstance(ids, list):
                vid = ids[0]
            elif isinstance(ids, tuple):
                vid = ids[0]
            else:
                vid = str(ids or "")
        except Exception:
            vid = str(ids or "")
        vid = str(vid or "").strip()
        if not vid:
            return {"list": []}
        if vid == "check":
            return {"list": []}
        ck_d = ("detail", vid)
        cd = self._cache_get(ck_d, 600, stale=86400 * 7, force=True)
        if cd and cd.get("list"):
            try:
                threading.Thread(target=self._bg_detail, args=(vid,), daemon=True).start()
            except Exception:
                pass
            return _desensitize(self._repair_pics(cd))
        j = self._api("/app/movie/getDetail?viewKey=" + quote(str(vid), safe=""))
        d = j.get("data")
        if not d:
            cd = self._cache_get(ck_d, 0, stale=86400 * 30, force=True)
            return _desensitize(self._repair_pics(cd)) if (cd and cd.get("list")) else None
        srcs = d.get("sourceInfoListVO") or []
        if not srcs:
            srcs = [d.get("sourceInfoVO") or {}]
        froms = []
        urls = []
        # 防封：缓存各线路独立 playDomain/imgDomain，供 playerContent 按线路取用
        try:
            self._line_cache[vid] = [str(x.get("playDomain") or "").rstrip("/") for x in srcs]
        except Exception:
            pass
        # 详情已返回 playUrl，缓存 15 分钟供播放复用（省一次 getPlayUrl 请求）
        try:
            _pu_now = str(d.get("playUrl") or "")
            if _pu_now:
                self._line_cache["_pu|" + vid] = (time.time(), _pu_now)
        except Exception:
            pass
        # ③ 播放页渠道：线路域后台入池，不阻塞详情
        try:
            _doms = list(self._line_cache.get(vid, []))
            for x in srcs:
                im = str(x.get("imgDomain") or "").rstrip("/")
                if im:
                    _doms.append(im)
            if _doms:
                threading.Thread(target=self._pool_add, args=(_doms,), daemon=True).start()
        except Exception:
            pass
        # 防封线路：API 只有单线路时，用池内多 API 域各建一条备份线路
        api_doms = []
        try:
            with self._pool_lock:
                api_doms = [d for d, _ in self._pool[:3]]
        except Exception:
            pass
        if not api_doms:
            api_doms = [self.host]
        for i, s in enumerate(srcs):
            base_ln = str(s.get("name") or ("线路%d" % (i + 1)))
            for _ai, _ad in enumerate(api_doms[:3]):
                ln = base_ln if _ai == 0 else ("%s-备%d" % (base_ln, _ai))
                froms.append(ln)
                urls.append("%s$%s" % (ln, self._play(vid, i, _ai)))
        tags = (d.get("tags") or "").strip()
        desc = (d.get("description") or "").strip()
        content = ""
        if tags:
            content = tags
        if desc and desc != "unkown":
            content = (content + "\n" + desc) if content else desc
        fanhao = (d.get("fanhao") or "").strip()
        if fanhao and fanhao != "unkown":
            content = (content + "\n番号:" + fanhao) if content else fanhao
        rel = (d.get("releaseDate") or "").strip()
        year = rel[:4] if rel else ""
        _out = {"list": [{"vod_id": vid,
                          "vod_name": (d.get("title") or "").lstrip("\ufeff"),
                          "vod_pic": self._vod_pic(d.get("poster"), name=(d.get("title") or "").lstrip("\ufeff"), sync=True),
                          "type_name": str(d.get("cid") or ""),
                          "vod_year": year,
                          "vod_content": content,
                          "vod_remarks": self._dur(d.get("duration")),
                          "vod_play_from": "$$$".join(froms),
                          "vod_play_url": "$$$".join(urls)}]}
        self._cache_put(ck_d, _out)
        return _desensitize(_out)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        kw = "".join(key.split()).lstrip("\ufeff") if key else ""
        if not kw:
            return {}
        q = "page=%d&pageSize=24&keyword=%s" % (page, quote(_enc_text(kw), safe=""))
        skey = "search|" + kw
        # SWR：搜索结果命中即回 + 后台刷新
        ck_s = ("search", kw, page)
        cs = self._cache_get(ck_s, 600, stale=86400)
        if cs and cs.get("list"):
            try:
                threading.Thread(target=self._bg_cat, args=(ck_s, q, skey), daemon=True).start()
            except Exception:
                pass
            return _desensitize(self._repair_pics(cs))
        records, total, pagecount = self._list_page("/app/movie/getList?" + q)
        self._maybe_warm(records)
        # (d) 去重：页内去重 + 会话内跨页去重（置顶内容多页重复）
        gseen = self._get_seen(skey)
        seen = set()
        vods = []
        for r in records:
            vid = str(r.get("viewKey") or r.get("id") or "")
            if not vid or vid in seen or vid in gseen:
                continue
            # 过滤无效条目：无标题
            if not str(r.get("title") or "").strip():
                continue
            seen.add(vid)
            gseen.add(vid)
            vods.append(self._vod(r, sync=True))
        self._save_seen(skey, gseen)
        out = {"list": vods, "page": page, "pagecount": pagecount or 1, "limit": 18, "total": total}
        if vods:
            self._cache_put(ck_s, out)
        return _desensitize(out)

    def _seen_path(self, tid):
        try:
            import os
            return os.path.join(os.path.expanduser("~"), ".wume_seen_%s.json" % str(tid))
        except Exception:
            return ""

    def _get_seen(self, tid):
        """翻页去重只在会话内（10 分钟）。原实现落盘永久 seen，
        导致第二次进同一分类时全部被过滤 → 空列表。"""
        try:
            ent = self._seen_mem.get(str(tid))
            if ent and time.time() - ent[0] < 600:
                return set(ent[1])
        except Exception:
            pass
        return set()

    def _save_seen(self, tid, gseen):
        try:
            lst = list(gseen)[-3000:]
            self._seen_mem[str(tid)] = (time.time(), set(lst))
        except Exception:
            pass

    def _probe_play(self, url, timeout=4):
        """实时校验播放地址（m3u8 看 #EXTM3U；直链看有内容）。"""
        try:
            if not url:
                return False
            b = self._fetch(url, timeout=timeout, ref=self._media_ref())
            if not b:
                return False
            if b"#EXTM3U" in b[:1024]:
                return True
            return len(b) > 2048
        except Exception:
            return False

    def playerContent(self, flag, id, vipFlags):
        u = str(id or "").strip()
        if not u:
            return ""
        idx, api_idx = 0, 0
        if "@" in u:
            try:
                u, _rest = u.rsplit("@", 1)
                if "!" in _rest:
                    _ix, _ax = _rest.split("!", 1)
                    idx, api_idx = int(_ix), int(_ax)
                else:
                    idx = int(_rest)
            except Exception:
                idx, api_idx = 0, 0
        # 防封：走指定 API 域解析
        api_dom = ""
        try:
            with self._pool_lock:
                _pool = [d for d, _ in self._pool]
            if 0 <= api_idx < len(_pool):
                api_dom = _pool[api_idx]
        except Exception:
            pass
        url = self._play_url(u, idx, api_dom)
        # 播放自愈①：实时校验，失败则清坏缓存 + 换域强制重取（最多 3 个备域）
        if url and not self._probe_play(url):
            self._line_cache.pop("_pu|" + str(u), None)
            url = ""
            try:
                with self._pool_lock:
                    _pl = [d for d, _ in self._pool]
                tries = 0
                for _ad in _pl:
                    if _ad == api_dom:
                        continue
                    u2 = self._play_url(u, idx, _ad, ignore_cache=True)
                    if u2 and self._probe_play(u2):
                        url = u2
                        self._line_cache["_pu|" + str(u)] = (time.time(), u2)
                        break
                    tries += 1
                    if tries >= 3:
                        break
            except Exception:
                pass
        # 播放自愈②：主域失败向池内换域重取（原址兜底，绝不空壳）
        if not url:
            try:
                with self._pool_lock:
                    _pool = [d for d, _ in self._pool]
                for _ad in _pool:
                    if _ad == api_dom:
                        continue
                    url = self._play_url(u, idx, _ad, ignore_cache=True)
                    if url and self._probe_play(url, timeout=3):
                        self._line_cache["_pu|" + str(u)] = (time.time(), url)
                        break
            except Exception:
                pass
        if not url:
            return ""
        if not self.isVideoFormat(url):
            return {"parse": 1, "url": url}
        return {"parse": 0, "url": url,
                "header": json.dumps({"User-Agent": _UA, "Referer": self._media_ref()})}

    def proxy(self, param):
        """壳代理回调别名（部分壳调 proxy，部分调 localProxy），统一转 localProxy。"""
        return self.localProxy(param)

    def localProxy(self, param):
        try:
            if isinstance(param, dict):
                q = dict(param)
            else:
                s = str(param or "").lstrip("?")
                if s.strip().startswith("{"):
                    try:
                        q = json.loads(s)
                    except Exception:
                        q = parse_qs(s)
                else:
                    q = parse_qs(s)
                    for k in list(q.keys()):
                        if isinstance(q[k], list) and q[k]:
                            q[k] = q[k][0]
            typ = q.get("type") or q.get("do") or ""
            raw = unquote(q.get("url") or q.get("u") or "")
            payload = ""
            if raw:
                if raw.startswith("lin|"):
                    payload = raw
                else:
                    payload = _b64d(raw) or raw
            if typ == "img":
                return self._lp_img(payload)
            if typ == "ts":
                return self._lp_ts(payload)
            if typ == "hls":
                return self._lp_hls(payload)
            return [500, "text/plain", b"", {}]
        except Exception:
            return [500, "text/plain", b"", {}]

    _IMG_CACHE_DIR = [None]

    def _imgdir(self):
        if self._IMG_CACHE_DIR[0]:
            return self._IMG_CACHE_DIR[0]
        cands = []
        try:
            cands.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".imgcache"))
        except Exception:
            pass
        cands.append("/storage/emulated/0/tmp/wmpimg")
        cands.append(os.path.join(tempfile.gettempdir(), "wmpimg"))
        for d in cands:
            try:
                os.makedirs(d, exist_ok=True)
                self._IMG_CACHE_DIR[0] = d
                return d
            except Exception:
                continue
        self._IMG_CACHE_DIR[0] = tempfile.gettempdir()
        return self._IMG_CACHE_DIR[0]

    def _sniff_img(self, data):
        if not data:
            return ""
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data.startswith(b"\xff\xd8"):
            return "image/jpeg"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"GIF8"):
            return "image/gif"
        return ""

    def _pic_bytes(self, url, prio=0):
        """取解密后的封面 (mime, data)，内存→磁盘→网络三级。线程安全。prio=1 前台优先。"""
        if not url or not url.startswith("http"):
            return "", b""
        mem = getattr(self, "_mem_img", None)
        if mem is None:
            mem = {}
            self._mem_img = mem
        hit = mem.get(url)
        if hit:
            return hit
        key = hashlib.md5(url.encode("utf-8")).hexdigest()
        fp = os.path.join(self._imgdir(), key)
        try:
            if os.path.exists(fp):
                data = open(fp, "rb").read()
                mime = self._sniff_img(data)
                if mime:
                    if len(mem) > 200:
                        mem.pop(next(iter(mem)))
                    mem[url] = (mime, data)
                    return mime, data
        except Exception:
            pass
        # singleflight：同一 URL 只下载一次（等前者完成后直接读缓存）
        _lk = None
        try:
            with self._pic_lk:
                if len(self._pic_locks) > 400:
                    self._pic_locks.clear()
                _lk = self._pic_locks.setdefault(url, threading.Lock())
        except Exception:
            _lk = None
        if _lk is not None:
            if not _lk.acquire(timeout=12):
                return "", b""
            try:
                hit = mem.get(url)
                if hit:
                    return hit
                try:
                    if os.path.exists(fp):
                        data = open(fp, "rb").read()
                        mm = self._sniff_img(data)
                        if mm:
                            if len(mem) > 200:
                                mem.pop(next(iter(mem)))
                            mem[url] = (mm, data)
                            return mm, data
                except Exception:
                    pass
                body = None
                for _att in range(2):
                    body = self._fetch(url, timeout=4 if _att == 0 else 5,
                                       ref=self._media_ref(), prio=prio)
                    if body:
                        break
                if not body:
                    return "", b""
                try:
                    dec = _unpad(_aes_dec(body))
                except Exception:
                    dec = b""
                for cand in (dec, body):
                    mime = self._sniff_img(cand)
                    if mime:
                        try:
                            open(fp, "wb").write(cand)
                        except Exception:
                            pass
                        if len(mem) > 200:
                            mem.pop(next(iter(mem)))
                        mem[url] = (mime, cand)
                        return mime, cand
                return "", b""
            finally:
                _lk.release()
        body = None
        for _att in range(2):
            body = self._fetch(url, timeout=4 if _att == 0 else 5,
                               ref=self._media_ref(), prio=prio)
            if body:
                break
        if not body:
            return "", b""
        try:
            dec = _unpad(_aes_dec(body))
        except Exception:
            dec = b""
        for cand in (dec, body):
            mime = self._sniff_img(cand)
            if mime:
                try:
                    open(fp, "wb").write(cand)
                except Exception:
                    pass
                if len(mem) > 200:
                    mem.pop(next(iter(mem)))
                mem[url] = (mime, cand)
                return mime, cand
        return "", b""

    def _warm_pics(self, urls, budget=3.0):
        """并行预热封面（带时间预算，避免弱网把列表拖死）。"""
        urls = [u for u in dict.fromkeys(urls) if u and u.startswith("http")]
        if not urls:
            return
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            ex = ThreadPoolExecutor(max_workers=4)
            futs = [ex.submit(self._pic_bytes, u) for u in urls[:18]]
            try:
                for _f in as_completed(futs, timeout=max(0.8, budget)):
                    pass
            except Exception:
                pass
            ex.shutdown(wait=False)
        except Exception:
            pass

    def _lp_img(self, url):
        # 壳在渲染线程同步等图：必须前台优先，否则被带宽门限退避→超时→404→封面空
        mime, data = self._pic_bytes(url, prio=1)
        if mime and data:
            return [200, mime, data, {}]
        return [404, "text/plain", b"", {}]

    def _lp_ts(self, url):
        if not url.startswith("http"):
            return [500, "text/plain", b"", {}]
        body = self._fetch(url, timeout=20, ref=self._media_ref())
        if not body:
            return [500, "text/plain", b"", {}]
        return [200, "video/mp2t", body, {}]

    def _lp_hls(self, payload):
        view_key = ""
        idx = 0
        if payload.startswith("lin|"):
            ps = payload.split("|")
            if len(ps) >= 2:
                view_key = ps[1]
            if len(ps) >= 3:
                try:
                    idx = int(ps[2])
                except Exception:
                    idx = 0
            real = self._play_url(view_key, idx)
        elif payload.startswith("http"):
            real = payload
        else:
            return [500, "text/plain", b"", {}]
        if not real.startswith("http"):
            return [500, "text/plain", b"", {}]
        body = self._fetch(real, timeout=15, ref=self._media_ref())
        if not body:
            return [500, "text/plain", b"", {}]
        txt = body.decode("utf-8", "ignore")
        if "#EXTM3U" not in txt:
            return [500, "text/plain", b"", {}]
        try:
            base = real[:real.rfind("/")]
        except Exception:
            base = real
        out = []
        for ln in txt.splitlines():
            if not ln.strip():
                out.append(ln)
                continue
            if ln.startswith("#"):
                out.append(ln)
                continue
            full = ln if ln.startswith("http") else (base.rstrip("/") + "/" + ln.lstrip("/"))
            out.append(self._proxy + "?type=ts&url=" + quote(_b64(full), safe=""))
        return [200, "application/vnd.apple.mpegurl", "\n".join(out).encode("utf-8"), {}]

    def _play_url(self, view_key, idx=0, api_dom="", ignore_cache=False):
        if not view_key:
            return ""
        # 复用详情返回的 playUrl（15 分钟内签名有效）；ignore_cache=True 供换域自愈跳过坏链
        if not ignore_cache:
            try:
                ent = self._line_cache.get("_pu|" + str(view_key))
                if ent and isinstance(ent, tuple) and time.time() - ent[0] < 900:
                    _pu = ent[1]
                    _dom = (self._playdomain or _IMG0).rstrip("/")
                    _url = _pu if _pu.startswith("http") else (_dom + "/" + _pu.lstrip("/"))
                    if _pu.startswith("http") and self._probe_play(_url, timeout=3):
                        return _url
                    # 缓存链已死：清除，强制走网络重取
                    self._line_cache.pop("_pu|" + str(view_key), None)
            except Exception:
                pass
        path = "/app/movie/getPlayUrl?viewKey=" + quote(str(view_key), safe="") + "&type=1"
        if api_dom:
            # 指定域直调（防封线路）
            try:
                body = self._fetch(api_dom.rstrip("/") + path, timeout=12)
                j = self._dec_json(body) if body else {}
                if not (j and j.get("data")):
                    self._mark_fail(api_dom)
                    j = self._api(path)
                else:
                    self._mark_ok(api_dom)
            except Exception:
                j = self._api(path)
        else:
            j = self._api(path)
        d = j.get("data")
        if not d:
            return ""
        pu = d.get("playUrl") or ""
        if not pu:
            return ""
        if pu.startswith("http"):
            return pu
        # 防封：优先用该线路独立 playDomain，失败回退全局
        dom = ""
        try:
            ds = self._line_cache.get(str(view_key)) or []
            if 0 <= idx < len(ds) and ds[idx]:
                dom = ds[idx]
        except Exception:
            dom = ""
        if not dom:
            dom = self._playdomain or _IMG0
        return dom.rstrip("/") + "/" + pu.lstrip("/")

    def isVideoFormat(self, url):
        u = str(url or "")
        if "proxy?" in u and ("type=ts" in u or "type=hls" in u):
            return True
        return bool(re.search(r"\.(?:m3u8|mp4)(?:$|[?#])", u, re.I))

    def manualVideoCheck(self):
        return True

    def destroy(self):
        for _s in (getattr(self, "session", None),
                   getattr(getattr(self, "_tls", None), "s", None)):
            try:
                if _s:
                    _s.close()
            except Exception:
                pass

#__STAMP_END__v1 （作者：tg傳説）
