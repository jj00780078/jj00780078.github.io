# -*- coding: utf-8 -*-
"""
安博直播（修复版）

契约与原版一致：main(item) / playlist(url) / play(url)。
修复点：纯 Python AES 兜底（无第三方库也能跑）、无 requests 走 urllib、
证书不校验、盾页识别、播放条目地址不再写死 127.0.0.1（--serve 按来访
Host 生成、命令行导出用局域网 IP、--entry 可指定）、--check 六步自检、
--mac/--cdn 与 anbo_live.json 配置、Spider 类（TVBox/FongMi type 3）、
缓存目录不可写时兜底到系统临时目录不崩。
"""
import json, os, time, random, hashlib, base64, re, ssl, socket, tempfile
from urllib.parse import urlsplit, parse_qs
from urllib.request import Request, urlopen
from urllib.error import HTTPError

try:
    import requests
except ImportError:
    requests = None

# ---------------------------------------------------------------- 纯 Python AES-128-CBC
def _gf_mul(a, b):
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

def _build_sboxes():
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x = _gf_mul(x, 3)
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    sbox = [0] * 256
    inv_sbox = [0] * 256
    for a in range(256):
        inv = 0 if a == 0 else exp[255 - log[a]]
        s = inv
        for r in (1, 2, 3, 4):
            s ^= ((inv << r) | (inv >> (8 - r))) & 0xFF
        s = (s ^ 0x63) & 0xFF
        sbox[a] = s
        inv_sbox[s] = a
    return sbox, inv_sbox

_SBOX, _INV_SBOX = _build_sboxes()
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]

class _PureAES:
    """AES-128-CBC 纯 Python 实现（数据长度须为 16 的倍数，填充在外层做）。"""
    def __init__(self, key, iv):
        key = bytes(key)
        if len(key) != 16:
            raise ValueError("AES-128 key 须为 16 字节")
        self.iv = bytes(iv)
        w = [list(key[i * 4:(i + 1) * 4]) for i in range(4)]
        for i in range(4, 44):
            t = list(w[i - 1])
            if i % 4 == 0:
                t = [_SBOX[t[1]] ^ _RCON[i // 4 - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        self.w = w

    def _add_rk(self, s, rnd):
        for c in range(4):
            word = self.w[rnd * 4 + c]
            for r in range(4):
                s[r + 4 * c] ^= word[r]

    @staticmethod
    def _shift(s, inv=False):
        out = [0] * 16
        for r in range(4):
            for c in range(4):
                src = (c - r) % 4 if inv else (c + r) % 4
                out[r + 4 * c] = s[r + 4 * src]
        return out

    @staticmethod
    def _mix(s, inv=False):
        out = [0] * 16
        for c in range(4):
            a = s[4 * c:4 * c + 4]
            if not inv:
                out[4 * c + 0] = _gf_mul(a[0], 2) ^ _gf_mul(a[1], 3) ^ a[2] ^ a[3]
                out[4 * c + 1] = a[0] ^ _gf_mul(a[1], 2) ^ _gf_mul(a[2], 3) ^ a[3]
                out[4 * c + 2] = a[0] ^ a[1] ^ _gf_mul(a[2], 2) ^ _gf_mul(a[3], 3)
                out[4 * c + 3] = _gf_mul(a[0], 3) ^ a[1] ^ a[2] ^ _gf_mul(a[3], 2)
            else:
                out[4 * c + 0] = _gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^ _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9)
                out[4 * c + 1] = _gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^ _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13)
                out[4 * c + 2] = _gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^ _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11)
                out[4 * c + 3] = _gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^ _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14)
        return out

    def _enc_block(self, blk):
        s = list(blk)
        self._add_rk(s, 0)
        for rnd in range(1, 10):
            s = [_SBOX[b] for b in s]
            s = self._shift(s)
            s = self._mix(s)
            self._add_rk(s, rnd)
        s = [_SBOX[b] for b in s]
        s = self._shift(s)
        self._add_rk(s, 10)
        return bytes(s)

    def _dec_block(self, blk):
        s = list(blk)
        self._add_rk(s, 10)
        for rnd in range(9, 0, -1):
            s = self._shift(s, inv=True)
            s = [_INV_SBOX[b] for b in s]
            self._add_rk(s, rnd)
            s = self._mix(s, inv=True)
        s = self._shift(s, inv=True)
        s = [_INV_SBOX[b] for b in s]
        self._add_rk(s, 0)
        return bytes(s)

    def encrypt(self, data):
        data = bytes(data)
        out, prev = b"", self.iv
        for i in range(0, len(data), 16):
            blk = bytes(x ^ y for x, y in zip(data[i:i + 16], prev))
            prev = self._enc_block(blk)
            out += prev
        return out

    def decrypt(self, data):
        data = bytes(data)
        out, prev = b"", self.iv
        for i in range(0, len(data), 16):
            blk = data[i:i + 16]
            out += bytes(x ^ y for x, y in zip(self._dec_block(blk), prev))
            prev = blk
        return out

# AES 后端：有库优先用库，没有就用纯 Python，永不因缺库瘫痪
AES_BACKEND = "pure-python"
try:
    from Crypto.Cipher import AES as _PA
    def _aes_new(key, iv):
        return _PA.new(bytes(key), _PA.MODE_CBC, bytes(iv))
    AES_BACKEND = "pycryptodome"
except Exception:
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        class _BC:
            def __init__(self, key, iv):
                self.e = Cipher(algorithms.AES(bytes(key)), modes.CBC(bytes(iv))).encryptor()
                self.d = Cipher(algorithms.AES(bytes(key)), modes.CBC(bytes(iv))).decryptor()
            def encrypt(self, d): return self.e.update(bytes(d)) + self.e.finalize()
            def decrypt(self, d): return self.d.update(bytes(d)) + self.d.finalize()
        def _aes_new(key, iv): return _BC(key, iv)
        AES_BACKEND = "cryptography"
    except Exception:
        def _aes_new(key, iv): return _PureAES(key, iv)

# ---------------------------------------------------------------- 配置与缓存
def _script_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()

ENTRY = "http://127.0.0.1:9978/ku9/js/ublive.js"   # App 内契约默认入口，保持不变
SITE = "https://www.twtvcdn.com/ul02"
APP_ID = "99185d988d8bd9d6acebc0af79d705c0"
APP_KEY = b"W@ms7+2HZ34<iZz>"
UA = "okhttp/3.12.0"
CONTENT_TYPE = "application/json; charset=utf-8"
CHARS = "0123456789abcdefghijklmnopqrstuvwxyz"
DEFAULT_CDN = "z02"
TOKEN_TTL = 3600000
MAC_TTL = 10 * 365 * 24 * 3600 * 1000
ERROR_CLOUDFLARE = "无法访问安博服务器，cloudflare盾拦截，请更换网络环境"
LAST_ERR = ""

# 配置优先级：命令行参数 > anbo_live.json > 缓存 > 默认/自动生成
_CONFIG = {}
try:
    with open(os.path.join(_script_dir(), "anbo_live.json"), encoding="utf-8") as _f:
        _CONFIG = json.load(_f) or {}
except Exception:
    _CONFIG = {}
CONFIG_CDN = str(_CONFIG.get("cdn") or "").strip()
CONFIG_ENTRY = str(_CONFIG.get("entry") or "").strip()
ENTRY_OVERRIDE = CONFIG_ENTRY

_CACHE_CANDIDATES = [
    os.path.join(_script_dir(), ".ublive_cache.json"),
    os.path.join(tempfile.gettempdir(), ".ublive_cache.json"),
]
_cache = {}
for _p in _CACHE_CANDIDATES:
    try:
        with open(_p, encoding="utf-8") as _f:
            _cache = json.load(_f) or {}
        break
    except Exception:
        continue

def cache_get(k):
    v = _cache.get(k)
    if not v: return ""
    if v.get("exp", 0) and v["exp"] < time.time() * 1000: return ""
    return v.get("v", "")

def cache_set(k, v, ttl):
    _cache[k] = {"v": v, "exp": int(time.time() * 1000 + ttl) if ttl else 0}
    for p in _CACHE_CANDIDATES:          # 脚本目录不可写就落临时目录，都失败也不崩
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(_cache, f, ensure_ascii=False)
            return
        except Exception:
            continue

MAC = str(_CONFIG.get("mac") or "").strip() or cache_get("ublive.mac")
if not MAC:
    MAC = "".join(random.choice(CHARS) for _ in range(12))
    cache_set("ublive.mac", MAC, MAC_TTL)

def set_mac(mac):
    global MAC
    mac = str(mac or "").strip()
    if mac:
        MAC = mac
        cache_set("ublive.mac", MAC, MAC_TTL)
        cache_set("ublive.token", "", TOKEN_TTL)   # 换机器码后旧 token 作废

def normalize_entry(entry):
    """把 --entry / 配置里的入口补全成订阅地址。"""
    e = str(entry or "").strip().rstrip("/")
    if not e:
        return ENTRY
    if not re.match(r"^https?://", e, re.I):
        e = "http://" + e
    if e.endswith("/ku9/js/ublive.js"):
        return e
    if urlsplit(e).path in ("", "/"):
        return e + "/ku9/js/ublive.js"
    return e

def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"

def qget(url, key):
    try:
        v = parse_qs(urlsplit(str(url)).query).get(key)
        if v and v[0] != "": return v[0]
    except Exception:
        pass
    m = re.search(r"[?&]" + re.escape(key) + r"=([^&]*)", str(url or ""))
    return m.group(1) if m else ""

def index_map_val(ch):
    if ch.isdigit(): return 10 + int(ch)
    if "a" <= ch <= "z": return 10 + ord(ch) - 97
    if "A" <= ch <= "Z": return 36 + ord(ch) - 65
    if ch == "+": return 62
    if ch == "/": return 63
    return 10

def rnd_str(n): return "".join(random.choice(CHARS) for _ in range(n))

def sub_enc(pos, s, iv):
    L = int(iv[pos]) if iv[pos].isdigit() else 10
    return s[:L] + rnd_str(L) + s[L:]

def sub_dec(pos, s, iv):
    L = int(iv[pos]) if iv[pos].isdigit() else 10
    return s[:L] + s[L * 2:]

def aes_encrypt(plain):
    iv = rnd_str(16).encode()
    raw = base64.b64encode(_aes_new(APP_KEY, iv).encrypt(_pad(plain.encode()))).decode()
    mixed = sub_enc(12, sub_enc(5, raw, iv.decode()), iv.decode())
    return json.dumps({"sign": rnd_str(index_map_val(mixed[-6])) + mixed, "iv": iv.decode()}, separators=(",", ":"))

def _pad(b):
    p = 16 - len(b) % 16
    return b + bytes([p]) * p

def aes_decrypt(sign, iv):
    p = index_map_val(sign[-6])
    text = sub_dec(5, sub_dec(12, sign[p:], iv), iv)
    raw = _aes_new(APP_KEY, iv.encode()).decrypt(base64.b64decode(text))
    if raw:
        pad = raw[-1]
        if 1 <= pad <= 16: raw = raw[:-pad]
    return raw.decode("utf-8")

def get_serial_md5(brand, mac, model):
    inner = hashlib.md5((brand + hashlib.md5(mac.encode()).hexdigest() + model +
                         hashlib.md5("Gooooogle".encode()).hexdigest() + "201306@202106>").encode()).hexdigest()
    return hashlib.md5((inner + "Ub").encode()).hexdigest()

def get_headers(token):
    device = json.dumps({
        "app_laguage": 2, "brand": "alps", "chip_id": "",
        "chip_id2": "b6afab3d0fdf18096ce822cf39abed1b",
        "cpu_api": "armeabi-v7a", "cpu_api2": "armeabi", "device_flag": "0", "device_v_date": "327",
        "mac": MAC, "model": "S900_Pro", "model2": "", "serial": get_serial_md5("alps", MAC, "S900_Pro"),
        "sun_xi_info": "[null]", "time": int(time.time() * 1000), "token": token, "ubcode": "00000000"
    }, separators=(",", ":"))
    return {"User-Agent": UA, "device_info": aes_encrypt(device), "content-type": CONTENT_TYPE}

_SSL_CTX = ssl._create_unverified_context()

def http_req(url, method, headers, body=None):
    """有 requests 用 requests，没有走 urllib；证书不校验。"""
    if requests is not None:
        try:
            r = requests.request(method, url, headers=headers, data=body, timeout=10, verify=False)
            return {"code": r.status_code, "body": r.text}
        except Exception:
            return None
    try:
        data = body.encode("utf-8") if isinstance(body, str) else body
        req = Request(url, data=data, headers=dict(headers or {}), method=method)
        with urlopen(req, timeout=10, context=_SSL_CTX) as resp:
            return {"code": resp.status, "body": resp.read().decode("utf-8", "replace")}
    except HTTPError as e:
        try:
            return {"code": e.code, "body": e.read().decode("utf-8", "replace")}
        except Exception:
            return {"code": e.code, "body": ""}
    except Exception:
        return None

def is_cf(t):
    return isinstance(t, str) and t.lstrip().lower().startswith("<html") and \
        ("cloudflare" in t.lower() or "attention required" in t.lower())

def brief(t):
    s = "" if t is None else str(t)
    return s[:200] + "..." if len(s) > 200 else s

def _parse_token_body(body):
    outer = json.loads(body)
    data = json.loads(aes_decrypt(outer["sign"], outer["iv"]))
    if str(data.get("return_code")) == "94":
        raise RuntimeError(data.get("return_txt") or "取 token 被拒（机器码可能被拉黑）")
    token = data.get("return_token")
    if not token:
        raise RuntimeError("获取 token 失败：服务器未返回 token")
    return token

def get_token(force=False):
    global LAST_ERR
    if not force:
        c = cache_get("ublive.token")
        if c: return c
    r = http_req(SITE + "/info.php?g=1", "GET", get_headers(APP_ID))
    if not r or r["code"] != 200 or not r["body"]:
        raise RuntimeError("取 token 无响应（网络不通或域名被挡）")
    if is_cf(r["body"]): raise RuntimeError(ERROR_CLOUDFLARE)
    token = _parse_token_body(r["body"])
    cache_set("ublive.token", token, TOKEN_TTL)
    return token

def normalize_cdn(cdn):
    if cdn is None or str(cdn).strip() == "":
        cdn = CONFIG_CDN
    cdn = str(cdn or "").strip()
    if cdn in ("", "null") or not re.fullmatch(r"[A-Za-z0-9_-]{1,12}", cdn): return DEFAULT_CDN
    return cdn

def build_play_url(uri, cdn):
    if uri is None: return None
    url = re.sub(r"\s+", "", str(uri).strip())
    if url == "": return None
    if not re.match(r"^https?://", url, re.I): url = "http://" + url
    if cdn: url = re.sub(r"z\d+\.", cdn + ".", url, count=1, flags=re.I)
    # http 的 zNN 节点在部分网络下 502，https 同节点可通（278 已验证的修法）
    url = re.sub(r"^http://(z\d+\.)", r"https://\1", url, count=1, flags=re.I)
    return url

# ---------------------------------------------------------------- 频道表（结构化）
_groups_cache = {"ts": 0, "data": None}

def fetch_groups(force=False):
    """拉频道表，返回 [{name, channels:[{cid, title, ids:[线路id...]}]}]。失败抛 RuntimeError 带阶段说明。"""
    global LAST_ERR
    now = time.time()
    if not force and _groups_cache["data"] and now - _groups_cache["ts"] < 300:
        return _groups_cache["data"]
    try:
        token = get_token()
    except Exception as e:
        token = ""; LAST_ERR = "取 token 失败: %s" % e
    r, last_body = None, ""
    for t in ([token, APP_ID] if token else [APP_ID]):
        r = http_req(SITE + "/live.php?g=1", "GET", get_headers(t))
        if r and r["body"]: last_body = r["body"]
        if r and r["code"] in (200, 0) and r["body"] and not is_cf(r["body"]): break
        r = None
    if not r or not r["body"]:
        raise RuntimeError("获取播放列表失败: 无响应" + (" / " + brief(last_body) if last_body else "")
                           + ("（%s）" % LAST_ERR if LAST_ERR else ""))
    if is_cf(r["body"]):
        raise RuntimeError(ERROR_CLOUDFLARE)
    try:
        outer = json.loads(r["body"])
        result = json.loads(aes_decrypt(outer["sign"], outer["iv"]))
    except Exception as e:
        raise RuntimeError("获取播放列表失败: 解析异常 %s / %s" % (brief(r["body"]), e))
    if str(result.get("return_code")) == "94":
        cache_set("ublive.token", "", TOKEN_TTL)
        try: token = get_token(True)
        except Exception: token = ""
        r = http_req(SITE + "/live.php?g=1", "GET", get_headers(token or APP_ID))
        if r and r["body"] and not is_cf(r["body"]):
            try:
                outer = json.loads(r["body"])
                result = json.loads(aes_decrypt(outer["sign"], outer["iv"]))
            except Exception:
                pass
        if str(result.get("return_code")) == "94":
            raise RuntimeError(result.get("return_txt") or "列表被拒")
    if not result.get("return_live"):
        raise RuntimeError("获取播放列表失败: 服务器未返回频道数据")
    try: get_token()
    except Exception as e: LAST_ERR = "取 token 失败: %s" % e
    pool, order = {}, []
    for g in result["return_live"]:
        gitem = {"name": g.get("name", ""), "cids": []}
        for ch in g.get("channel") or []:
            cid = ch.get("cid")
            item = pool.setdefault(cid, {"cid": cid, "title": ch.get("title", ""), "ids": []})
            item["ids"].append(ch.get("id"))
            if cid not in gitem["cids"]: gitem["cids"].append(cid)
        order.append(gitem)
    groups = []
    for gitem in order:
        groups.append({
            "name": gitem["name"],
            "channels": [pool[cid] for cid in gitem["cids"] if cid in pool],
        })
    _groups_cache["ts"] = now
    _groups_cache["data"] = groups
    return groups

def playlist(url="", entry=None):
    global LAST_ERR
    cdn = normalize_cdn(qget(url, "cdn"))
    ent = normalize_entry(entry or qget(url, "entry") or ENTRY_OVERRIDE) if (entry or qget(url, "entry") or ENTRY_OVERRIDE) else ENTRY
    try:
        groups = fetch_groups()
    except Exception as e:
        LAST_ERR = str(e)
        return "UBLIVE,#genre#\n%s,%s?id=-1\n" % (LAST_ERR, ent)
    out = ""
    for g in groups:
        out += str(g["name"]).replace(",", " ") + ",#genre#\n"
        for ch in g["channels"]:
            urls = ["%s?id=%s&cdn=%s" % (ent, i, cdn) for i in ch["ids"]]
            out += str(ch["title"]).replace(",", " ") + "," + "#".join(urls) + "\n"
    return out

def play(url):
    global LAST_ERR
    id = qget(url, "id")
    if id == "-1": return "UBLIVE播放失败: " + (LAST_ERR or "列表失败")
    if not id: return "UBLIVE播放失败: 参数错误：缺少 id"
    cdn = normalize_cdn(qget(url, "cdn"))
    token = cache_get("ublive.token")
    if not token:
        try: token = get_token(True)
        except Exception as e: return "UBLIVE播放失败: %s" % e
    raw = ""
    for attempt in range(2):
        try:
            r = http_req(SITE + "/uri.php", "POST", get_headers(token),
                         aes_encrypt(json.dumps({"id": id, "re": 0}, separators=(",", ":"))))
            if not r or r["code"] not in (200, 0) or not r["body"]:
                if attempt == 0:
                    try: token = get_token(True)
                    except Exception as e: return "UBLIVE播放失败: %s" % e
                    continue
                return "UBLIVE播放失败: 「%s」取播放址无响应" % id
            raw = r["body"]
            if is_cf(raw): return "UBLIVE播放失败: " + ERROR_CLOUDFLARE
            data = json.loads(aes_decrypt(json.loads(raw)["sign"], json.loads(raw)["iv"]))
            if str(data.get("return_code")) == "94":
                if attempt == 0:
                    cache_set("ublive.token", "", TOKEN_TTL)
                    try: token = get_token(True)
                    except Exception as e: return "UBLIVE播放失败: %s" % e
                    continue
                return "UBLIVE播放失败: " + (data.get("return_txt") or "取播放址被拒")
            play_url = build_play_url(data.get("return_uri"), cdn)
            if not play_url:
                if attempt == 0:   # 偶发空地址：刷 token 同节点重试一次
                    cache_set("ublive.token", "", TOKEN_TTL)
                    try: token = get_token(True)
                    except Exception as e: return "UBLIVE播放失败: %s" % e
                    continue
                return "UBLIVE播放失败: 服务器未返回有效播放地址"
            return {"url": play_url, "headers": {"User-Agent": UA}}
        except Exception as e:
            if attempt == 0:
                try: token = get_token(True)
                except Exception as e2: return "UBLIVE播放失败: %s" % e2
                continue
            return "UBLIVE播放失败: %s / %s" % (brief(raw), e)
    return "UBLIVE播放失败: 解析播放地址失败"

def main(item=""):
    url = item if isinstance(item, str) else (item or {}).get("url") or (item or {}).get("href") or ""
    proxy, proxyport = qget(url, "proxy"), qget(url, "proxyport")
    if proxy:
        try:
            os.environ["HTTP_PROXY"] = "http://%s:%s" % (proxy, proxyport or "0")
            os.environ["HTTPS_PROXY"] = os.environ["HTTP_PROXY"]
            if requests is not None:
                requests.session().trust_env = False
        except Exception:
            pass
    return play(url) if qget(url, "id") != "" else playlist(url)

# ---------------------------------------------------------------- Spider（TVBox/FongMi type 3）
class Spider:
    """分类=频道分组，详情集数=频道线路，playerContent 返回直链+headers。"""
    def getName(self):
        return "安博直播"

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend.strip().startswith("{"):
            try: cfg = json.loads(extend)
            except Exception: cfg = {}
        if cfg.get("mac"):
            set_mac(cfg["mac"])
        if cfg.get("cdn"):
            global CONFIG_CDN
            CONFIG_CDN = str(cfg["cdn"])
        return None

    def _groups(self):
        try:
            return fetch_groups()
        except Exception:
            return []

    @staticmethod
    def _vod(ch, group_name):
        return {
            "vod_id": str(ch["cid"]),
            "vod_name": ch["title"],
            "vod_pic": "",
            "vod_remarks": group_name,
        }

    def homeContent(self, filter=False):
        groups = self._groups()
        classes = [{"type_id": g["name"], "type_name": g["name"]} for g in groups]
        lst = [self._vod(ch, groups[0]["name"]) for ch in groups[0]["channels"]] if groups else []
        return {"class": classes, "list": lst, "filters": {}}

    def homeVideoContent(self):
        groups = self._groups()
        lst = [self._vod(ch, groups[0]["name"]) for ch in groups[0]["channels"]] if groups else []
        return {"list": lst}

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        groups = self._groups()
        lst = []
        for g in groups:
            if g["name"] == tid:
                lst = [self._vod(ch, g["name"]) for ch in g["channels"]]
                break
        return {"list": lst, "page": int(pg or 1), "pagecount": 1, "limit": len(lst), "total": len(lst)}

    def detailContent(self, ids):
        cid = str(ids[0]) if ids else ""
        for g in self._groups():
            for ch in g["channels"]:
                if str(ch["cid"]) == cid:
                    play_url = "#".join("线路%d$%s" % (i + 1, pid) for i, pid in enumerate(ch["ids"]))
                    return {"list": [{
                        "vod_id": cid,
                        "vod_name": ch["title"],
                        "vod_pic": "",
                        "type_name": g["name"],
                        "vod_remarks": g["name"],
                        "vod_play_from": "安博直播",
                        "vod_play_url": play_url,
                    }]}
        return {"list": []}

    def playerContent(self, flag, id, vipFlags=None):
        r = play("?id=%s&cdn=%s" % (id, normalize_cdn(None)))
        if isinstance(r, dict) and r.get("url"):
            return {"parse": 0, "playUrl": "", "url": r["url"], "header": r.get("headers") or {}}
        return {"parse": 0, "playUrl": "", "url": "", "header": {}, "error": str(r)}

    def searchContent(self, key, quick=False):
        key = str(key or "").strip().lower()
        lst = []
        if key:
            for g in self._groups():
                for ch in g["channels"]:
                    if key in str(ch["title"]).lower():
                        lst.append(self._vod(ch, g["name"]))
        return {"list": lst}

    def localProxy(self, param):
        return [404, "text/plain", ""]

# ---------------------------------------------------------------- 自检与命令行
def _nist_vector_ok():
    # NIST SP 800-38A F.2.1 CBC-AES128
    key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    iv = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    pt = bytes.fromhex("6bc1bee22e409f96e93d7e117393172a"
                       "ae2d8a571e03ac9c9eb76fac45af8e51"
                       "30c81c46a35ce411e5fbc1191a0a52ef"
                       "f69f2445df4f9b17ad2b417be66c3710")
    ct = bytes.fromhex("7649abac8119b246cee98e9b12e9197d"
                       "5086cb9b507219ee95db113a917678b2"
                       "73bed6b8e3c1743b7116e69e22229516"
                       "3ff1caa1681fac09120eca307586e1a7")
    pure = _PureAES(key, iv)
    return pure.encrypt(pt) == ct and _PureAES(key, iv).decrypt(ct) == pt

def run_check():
    ok_all = True
    def report(n, name, ok, extra=""):
        nonlocal ok_all
        ok_all = ok_all and ok
        print("%d/6 %s %s%s" % (n, name, "OK" if ok else "FAIL", ("（%s）" % extra) if extra else ""))

    try:
        report(1, "AES 自检", _nist_vector_ok(), "纯Python实现对NIST向量，当前后端=%s" % AES_BACKEND)
    except Exception as e:
        report(1, "AES 自检", False, str(e))

    try:
        plain = json.dumps({"check": "anbo", "n": 12345}, separators=(",", ":"))
        enc = json.loads(aes_encrypt(plain))
        report(2, "协议加解密自检", aes_decrypt(enc["sign"], enc["iv"]) == plain)
    except Exception as e:
        report(2, "协议加解密自检", False, str(e))

    resp = http_req(SITE + "/info.php?g=1", "GET", get_headers(APP_ID))
    if not resp or not resp["body"]:
        report(3, "连服务器", False, "无响应（网络不通或域名被挡）")
        report(4, "取 token", False, "上一步失败，跳过")
        report(5, "拉频道表", False, "上一步失败，跳过")
        report(6, "取播放地址", False, "上一步失败，跳过")
        return 1
    if is_cf(resp["body"]):
        report(3, "连服务器", False, ERROR_CLOUDFLARE)
        report(4, "取 token", False, "被盾拦，跳过")
        report(5, "拉频道表", False, "被盾拦，跳过")
        report(6, "取播放地址", False, "被盾拦，跳过")
        return 1
    report(3, "连服务器", resp["code"] in (200, 0), "HTTP %s" % resp["code"])

    try:
        token = _parse_token_body(resp["body"])
        cache_set("ublive.token", token, TOKEN_TTL)
        report(4, "取 token", True)
    except Exception as e:
        report(4, "取 token", False, str(e))
        report(5, "拉频道表", False, "上一步失败，跳过")
        report(6, "取播放地址", False, "上一步失败，跳过")
        return 1

    try:
        groups = fetch_groups(force=True)
        nch = sum(len(g["channels"]) for g in groups)
        report(5, "拉频道表", bool(groups and nch), "%d 类 / %d 频道" % (len(groups), nch))
        first_id = None
        for g in groups:
            for ch in g["channels"]:
                if ch["ids"]:
                    first_id = ch["ids"][0]
                    break
            if first_id is not None:
                break
    except Exception as e:
        report(5, "拉频道表", False, str(e))
        report(6, "取播放地址", False, "上一步失败，跳过")
        return 1

    try:
        r = play("?id=%s&cdn=%s" % (first_id, normalize_cdn(None)))
        if isinstance(r, dict) and r.get("url"):
            report(6, "取播放地址", True, urlsplit(r["url"]).netloc)
        else:
            report(6, "取播放地址", False, str(r))
    except Exception as e:
        report(6, "取播放地址", False, str(e))
    return 0 if ok_all else 1

def serve(port):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            host = self.headers.get("Host") or ("%s:%d" % (lan_ip(), port))
            entry = "http://%s/ku9/js/ublive.js" % host   # 按来访地址生成，不写死 127.0.0.1
            if qget(self.path, "id") != "":
                r = play(self.path)
                body = json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else str(r)
                ctype = "application/json; charset=utf-8" if isinstance(r, dict) else "text/plain; charset=utf-8"
            else:
                body = playlist(self.path, entry=entry)
                ctype = "text/plain; charset=utf-8"
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def log_message(self, *a):
            pass
    print("订阅地址: http://%s:%d/ku9/js/ublive.js" % (lan_ip(), port), flush=True)
    HTTPServer(("0.0.0.0", port), H).serve_forever()

def _cli(argv):
    global ENTRY_OVERRIDE, CONFIG_CDN
    args = list(argv)
    def take(flag):
        if flag in args:
            i = args.index(flag)
            val = args[i + 1] if i + 1 < len(args) else ""
            del args[i:i + 2]
            return val
        return None
    mac = take("--mac")
    if mac:
        set_mac(mac)
    cdn = take("--cdn")
    if cdn:
        CONFIG_CDN = cdn
    entry = take("--entry")
    if entry:
        ENTRY_OVERRIDE = entry
    if "--check" in args:
        return run_check()
    if "--serve" in args:
        i = args.index("--serve")
        port = 9978
        if i + 1 < len(args) and args[i + 1].isdigit():
            port = int(args[i + 1])
        serve(port)
        return 0
    if args:   # 带地址参数：按原契约 main(url)
        r = main(args[0])
        print(json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else r)
        return 0
    # 无参数导出清单：条目地址用局域网 IP（或 --entry/配置指定），不再写死 127.0.0.1
    ent = normalize_entry(ENTRY_OVERRIDE) if ENTRY_OVERRIDE else "http://%s:9978/ku9/js/ublive.js" % lan_ip()
    print(playlist("", entry=ent), end="")
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv[1:]))
