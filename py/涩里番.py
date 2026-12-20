import json
import time
import uuid
import hmac
import hashlib
import base64
import urllib.request
import urllib.parse
import ssl

_SSL_CTX = ssl._create_unverified_context()

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        def getProxyUrl(self):
            return "http://127.0.0.1:9978/proxy?do=py"

_BASE = "https://dvfu3r1d1g0kn.cloudfront.net"
_IMG = "https://nysxo.zptaev.cn/"
_REQ_KEY = "jR6dO6fT1yD9zY7u"
_RESP_KEY = "vEukA&w15z4VAD3kAY#fkL#rBnU!WDhN"
_IMG_KEY = b"2019ysapp7527"
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

_CATS = [
    ("cv", "动漫"),
    ("live", "直播"),
    ("v1", "视频"),
    ("v2", "视频二"),
    ("v3", "长视频"),
    ("playlet", "短剧"),
    ("short", "抖音"),
    ("found", "抖音发现"),
]


_SBOX = []
_INV_SBOX = [0] * 256
_RCON = [1, 2, 4, 8, 16, 32, 64]


def _init_sbox():
    if _SBOX:
        return
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        q &= 0xFF
        x = q
        s = q
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            x ^= s
        x ^= 0x63
        sbox[p] = x & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    _SBOX.extend(sbox)
    for i, v in enumerate(sbox):
        _INV_SBOX[v] = i


def _key_expand(key):
    _init_sbox()
    w = [list(key[i:i + 4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        temp = list(w[i - 1])
        if i % 8 == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // 8 - 1], _SBOX[temp[2]],
                    _SBOX[temp[3]], _SBOX[temp[0]]]
        elif i % 8 == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - 8][j] ^ temp[j] for j in range(4)])
    return w


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
        b >>= 1
    return r


def _decrypt_block(block, w):
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]

    def add_rk(rnd):
        for c in range(4):
            for r in range(4):
                s[r][c] ^= w[rnd * 4 + c][r]

    add_rk(14)
    for rnd in range(13, 0, -1):
        for r in range(4):
            s[r] = [s[r][(c - r) % 4] for c in range(4)]
        for r in range(4):
            for c in range(4):
                s[r][c] = _INV_SBOX[s[r][c]]
        add_rk(rnd)
        for c in range(4):
            a = [s[r][c] for r in range(4)]
            s[0][c] = _gmul(a[0], 14) ^ _gmul(a[1], 11) ^ _gmul(a[2], 13) ^ _gmul(a[3], 9)
            s[1][c] = _gmul(a[0], 9) ^ _gmul(a[1], 14) ^ _gmul(a[2], 11) ^ _gmul(a[3], 13)
            s[2][c] = _gmul(a[0], 13) ^ _gmul(a[1], 9) ^ _gmul(a[2], 14) ^ _gmul(a[3], 11)
            s[3][c] = _gmul(a[0], 11) ^ _gmul(a[1], 13) ^ _gmul(a[2], 9) ^ _gmul(a[3], 14)
    for r in range(4):
        s[r] = [s[r][(c - r) % 4] for c in range(4)]
    for r in range(4):
        for c in range(4):
            s[r][c] = _INV_SBOX[s[r][c]]
    add_rk(0)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def _aes_cbc_decrypt_pure(key, iv, data):
    w = _key_expand(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        dec = _decrypt_block(block, w)
        out.extend(dec[j] ^ prev[j] for j in range(16))
        prev = block
    return bytes(out)


def _aes_cbc_decrypt(key, iv, data):
    try:
        from javax.crypto import Cipher
        from javax.crypto.spec import SecretKeySpec, IvParameterSpec
        cipher = Cipher.getInstance("AES/CBC/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(key, "AES"),
                    IvParameterSpec(iv))
        return bytes(cipher.doFinal(data))
    except Exception:
        pass
    try:
        import ctypes
        import ctypes.util
        lib = ctypes.CDLL(ctypes.util.find_library("crypto") or "libcrypto.so")
        lib.EVP_CIPHER_CTX_new.restype = ctypes.c_void_p
        lib.EVP_aes_256_cbc.restype = ctypes.c_void_p
        lib.EVP_DecryptInit_ex.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_char_p, ctypes.c_char_p]
        lib.EVP_CIPHER_CTX_set_padding.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.EVP_DecryptUpdate.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
            ctypes.c_char_p, ctypes.c_int]
        lib.EVP_DecryptFinal_ex.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
        lib.EVP_CIPHER_CTX_free.argtypes = [ctypes.c_void_p]
        ctx = lib.EVP_CIPHER_CTX_new()
        try:
            lib.EVP_DecryptInit_ex(ctx, lib.EVP_aes_256_cbc(), None, key, iv)
            lib.EVP_CIPHER_CTX_set_padding(ctx, 0)
            out = ctypes.create_string_buffer(len(data) + 32)
            out_len = ctypes.c_int(0)
            lib.EVP_DecryptUpdate(ctx, out, ctypes.byref(out_len), data, len(data))
            total = out_len.value
            fin_len = ctypes.c_int(0)
            lib.EVP_DecryptFinal_ex(ctx, ctypes.byref(out, total),
                                    ctypes.byref(fin_len))
            total += fin_len.value
            return out.raw[:total]
        finally:
            lib.EVP_CIPHER_CTX_free(ctx)
    except Exception:
        pass
    return _aes_cbc_decrypt_pure(key, iv, data)


def _decrypt_data(s):
    raw = base64.b64decode(s)
    o, r = raw[:12], raw[12:]
    sb = _RESP_KEY.encode("utf-8") + o
    d = hashlib.sha256(sb).digest()[8:24]
    h = d + sb[:22]
    m = hashlib.sha256(h).digest()
    a = sb[22:] + d
    b = hashlib.sha256(a).digest()
    key = m[0:8] + b[8:24] + m[24:32]
    iv = b[0:4] + m[12:20] + b[28:32]
    pt = _aes_cbc_decrypt(key, iv, r)
    pad = pt[-1]
    if 0 < pad <= 16:
        pt = pt[:-pad]
    return json.loads(pt.decode("utf-8", "ignore"))


class Spider(_BaseSpider):
    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self._token = ""
        self._token_time = 0
        self._dev_id = str(uuid.uuid4())
        self._cover_cache = {}
        self._list_cache = {}
        self._live_cache = {}
        self._live_probe_cache = {}
        self._cat_cache = {}
        self._detail_cache = {}
        self._home_cache = None
        self._tls = None
        self._prewarm_started = False
        self._start_prewarm()

    def getName(self):
        return "涩里番"

    def init(self, extend=""):
        self._start_prewarm()

    def _start_prewarm(self):
        if getattr(self, "_prewarm_started", False):
            return
        self._prewarm_started = True
        try:
            import threading
            for target in (self._prewarm_live, self._prewarm_all,
                           self._token_loop):
                threading.Thread(target=target, daemon=True).start()
        except Exception:
            pass

    def _token_loop(self):
        while True:
            time.sleep(1200)
            try:
                self._ensure_token(force=True)
            except Exception:
                pass

    def _prewarm_all(self):
        try:
            self._ensure_token()
            self.homeVideoContent()
            from concurrent.futures import ThreadPoolExecutor
            tids = [tid for tid, _name in _CATS if tid != "live"]
            with ThreadPoolExecutor(max_workers=7) as ex:
                list(ex.map(lambda t: self.categoryContent(t, 1), tids))
        except Exception:
            pass

    def _prefetch_covers(self, items):
        try:
            import threading
            covers = []
            for it in items[:60]:
                pic = it.get("vod_pic") or ""
                if "type=pic&url=" in pic:
                    covers.append(urllib.parse.unquote(
                        pic.split("type=pic&url=", 1)[1]))
            covers = [c for c in covers if c not in self._cover_cache]
            vids = [it.get("vod_id") for it in items[:6]
                    if it.get("vod_id") and not str(it.get("vod_id")).startswith("live_")]
            if not covers and not vids:
                return
            def work():
                from concurrent.futures import ThreadPoolExecutor
                if covers:
                    with ThreadPoolExecutor(max_workers=8) as ex:
                        list(ex.map(lambda c: self.localProxy({"url": c}),
                                    covers))
                for v in vids:
                    if v not in self._detail_cache:
                        self.detailContent([v])
            threading.Thread(target=work, daemon=True).start()
        except Exception:
            pass

    def _prewarm_live(self):
        try:
            raw = self._live_list()
            self._filter_live(raw, deadline=60)
        except Exception:
            pass

    def _live_list(self):
        cached = getattr(self, "_live_list_cache", None)
        if cached and time.time() - cached[1] < 600:
            return cached[0]
        resp = self._api("/api/app/live/recommended",
                         {"pageNum": 1, "pageSize": 1000})
        raw = [it for it in ((resp.get("data") or {}).get("list") or [])
               if it.get("stream")]
        self._live_list_cache = (raw, time.time())
        return raw

    def destroy(self):
        pass

    def _headers(self, token=None):
        h = {"User-Agent": _UA, "Referer": _BASE + "/",
             "Content-Type": "application/json", "Accept-Encoding": "gzip"}
        if token:
            h["Authorization"] = token
        return h

    def _read(self, resp):
        try:
            raw = resp.read()
        except Exception as e:
            raw = getattr(e, "partial", b"") or b""
        if resp.headers.get("Content-Encoding") == "gzip" and raw:
            try:
                import gzip
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw

    def _post(self, path, data=None, token=None, timeout=20):
        body = json.dumps(data or {}).encode("utf-8")
        try:
            import threading, http.client
            if self._tls is None:
                self._tls = threading.local()
            conn = getattr(self._tls, "api_conn", None)
            if conn is None:
                host = urllib.parse.urlparse(_BASE).netloc
                conn = http.client.HTTPSConnection(host, timeout=15,
                                                   context=_SSL_CTX)
                self._tls.api_conn = conn
            conn.request("POST", path, body, self._headers(token))
            r = conn.getresponse()
            raw = r.read()
            if r.getheader("Content-Encoding") == "gzip" and raw:
                import gzip
                raw = gzip.decompress(raw)
            resp = json.loads(raw.decode("utf-8", "ignore"))
            if isinstance(resp, dict) and isinstance(resp.get("data"), str):
                try:
                    resp["data"] = _decrypt_data(resp["data"])
                except Exception:
                    resp["data"] = {}
            return resp
        except Exception:
            try:
                self._tls.api_conn.close()
            except Exception:
                pass
            if self._tls is not None:
                self._tls.api_conn = None
        for _ in range(3):
            req = urllib.request.Request(_BASE + path, data=body, method="POST",
                                         headers=self._headers(token))
            try:
                with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as r:
                    raw = self._read(r)
                resp = json.loads(raw.decode("utf-8", "ignore"))
                if isinstance(resp, dict) and isinstance(resp.get("data"), str):
                    try:
                        resp["data"] = _decrypt_data(resp["data"])
                    except Exception:
                        resp["data"] = {}
                return resp
            except Exception:
                continue
        return {}

    def _ensure_token(self, force=False):
        if self._token and not force and time.time() - self._token_time < 1500:
            return self._token
        resp = self._post("/api/app/login/guest",
                          {"devId": self._dev_id, "deviceId": self._dev_id,
                           "sysType": "h5_pc", "channel": ""})
        token = ((resp.get("data") or {}).get("token")) or ""
        if token:
            self._token = token
            self._token_time = time.time()
        return self._token

    def _api(self, path, data=None):
        token = self._ensure_token()
        resp = self._post(path, data, token)
        if resp.get("code") != 200:
            token = self._ensure_token(force=True)
            resp = self._post(path, data, token)
        if resp.get("code") != 200:
            resp = self._post(path, data, token)
        return resp

    def _pic(self, cover):
        if not cover:
            return _BASE + "/logo.png"
        if cover.startswith("http"):
            return cover
        try:
            proxy = self.getProxyUrl()
        except Exception:
            proxy = ""
        if proxy:
            return proxy + "&type=pic&url=" + urllib.parse.quote(cover, safe="")
        return _IMG + cover

    def _fmt_time(self, sec):
        try:
            sec = int(sec)
        except Exception:
            return ""
        if sec <= 0:
            return ""
        m, s = divmod(sec, 60)
        h, m = divmod(m, 60)
        if h:
            return "%d:%02d:%02d" % (h, m, s)
        return "%d:%02d" % (m, s)

    def _cv_item(self, it):
        remarks = ""
        chapter = it.get("newChapter") or it.get("chapterNum") or 0
        if chapter:
            remarks = "全%s集" % chapter
        return {
            "vod_id": "cv_%s" % it.get("videoId"),
            "vod_name": it.get("title") or "",
            "vod_pic": self._pic(it.get("coverImg") or ""),
            "vod_remarks": remarks,
        }

    def _m_item(self, it):
        return {
            "vod_id": "m_%s" % it.get("id"),
            "vod_name": it.get("title") or "",
            "vod_pic": self._pic(it.get("coverImg") or ""),
            "vod_remarks": self._fmt_time(it.get("playTime")),
        }

    def _pl_item(self, it):
        return {
            "vod_id": "pl_%s" % it.get("id"),
            "vod_name": it.get("title") or "",
            "vod_pic": self._pic(it.get("coverImg") or ""),
            "vod_remarks": "",
        }

    def _live_item(self, it):
        self._live_cache[str(it.get("id"))] = it
        viewers = it.get("viewersCount") or 0
        remarks = "%s人" % viewers if viewers else "直播中"
        return {
            "vod_id": "live_%s" % it.get("id"),
            "vod_name": it.get("username") or "",
            "vod_pic": it.get("snapshot") or it.get("avatarUrl") or _BASE + "/logo.png",
            "vod_remarks": remarks,
        }

    def homeContent(self, filter=False, *args, **kwargs):
        return {"class": [{"type_id": tid, "type_name": name}
                          for tid, name in _CATS]}

    def homeVideoContent(self, *args, **kwargs):
        if self._home_cache and time.time() - self._home_cache[1] < 300:
            return self._home_cache[0]
        items = []
        try:
            resp = self._api("/api/app/comicsvideo/home", {})
            for it in ((resp.get("data") or {}).get("comicsList") or []):
                items.append(self._cv_item(it))
        except Exception:
            pass
        try:
            resp = self._api("/api/app/media/video/list",
                             {"mediaType": 1, "pageNum": 1, "pageSize": 100})
            for it in ((resp.get("data") or {}).get("mediaList") or []):
                items.append(self._m_item(it))
        except Exception:
            pass
        result = {"list": items}
        if items:
            self._home_cache = (result, time.time())
            self._prefetch_covers(items)
        return result

    def categoryContent(self, tid, pg, filter=False, extend=None, *args, **kwargs):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        cache_key = (tid, pg)
        cached = self._cat_cache.get(cache_key)
        if cached and time.time() - cached[1] < 600:
            return cached[0]
        if cached and not getattr(self, "_refreshing", None):
            self._refreshing = True
            try:
                import threading

                def refresh():
                    try:
                        self._cat_cache.pop(cache_key, None)
                        self.categoryContent(tid, pg)
                    except Exception:
                        pass
                    self._refreshing = False

                threading.Thread(target=refresh, daemon=True).start()
            except Exception:
                self._refreshing = False
            return cached[0]
        items = []
        try:
            if tid == "cv":
                if pg == 1:
                    resp = self._api("/api/app/comicsvideo/home",
                                     {"pageSize": 24, "pageNum": 1})
                    for it in ((resp.get("data") or {}).get("comicsList") or []):
                        if it.get("videoId"):
                            items.append(self._cv_item(it))
                resp = self._api("/api/app/media/topic/details",
                                 {"id": 10359, "pageNum": pg, "pageSize": 200})
                for it in ((resp.get("data") or {}).get("mediaList") or []):
                    items.append(self._m_item(it))
            elif tid in ("v1", "v2", "v3"):
                mt = int(tid[1])
                resp = self._api("/api/app/media/video/list",
                                 {"mediaType": mt, "pageNum": pg, "pageSize": 200})
                for it in ((resp.get("data") or {}).get("mediaList") or []):
                    items.append(self._m_item(it))
            elif tid == "short":
                resp = self._api("/api/app/media/short/hot",
                                 {"pageNum": pg, "pageSize": 200})
                for it in ((resp.get("data") or {}).get("mediaList") or []):
                    items.append(self._m_item(it))
            elif tid == "found":
                resp = self._api("/api/app/media/short/found",
                                 {"pageNum": pg, "pageSize": 200})
                for it in ((resp.get("data") or {}).get("mediaList") or []):
                    items.append(self._m_item(it))
            elif tid == "playlet":
                resp = self._api("/api/app/media/video/list",
                                 {"mediaType": 8, "pageNum": pg, "pageSize": 60})
                for it in ((resp.get("data") or {}).get("mediaList") or []):
                    items.append(self._pl_item(it))
            elif tid == "live":
                for it in self._filter_live(self._live_list()):
                    items.append(self._live_item(it))
        except Exception:
            items = []
        result = {"list": items, "page": pg, "pagecount": 9999,
                  "limit": len(items) if items else 20, "total": 9999}
        if items:
            if len(self._cat_cache) > 60:
                self._cat_cache.clear()
            self._cat_cache[cache_key] = (result, time.time())
            self._prefetch_covers(items)
        return result

    def _fetch_text(self, url, timeout=1.5):
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as r:
            return self._read(r).decode("utf-8", "ignore")

    def _live_playable(self, it):
        stream = it.get("stream") or ""
        cached = self._live_probe_cache.get(stream)
        if cached and time.time() - cached[1] < 300:
            return cached[0]
        ok = None
        try:
            text = self._fetch_text(stream)
            variants = [l for l in text.splitlines() if l.startswith("http")]
            if variants:
                self._fetch_text(variants[0])
                ok = True
        except urllib.error.HTTPError as e:
            ok = False if e.code in (401, 403, 404) else None
        except Exception:
            ok = None
        self._live_probe_cache[stream] = (ok, time.time())
        return ok

    def _filter_live(self, raw, deadline=3.5):
        if not raw:
            return raw
        try:
            from concurrent.futures import ThreadPoolExecutor, wait
            ex = ThreadPoolExecutor(max_workers=64)
            try:
                futs = {ex.submit(self._live_playable, it): it for it in raw}
                done, pending = wait(futs, timeout=deadline)
                kept = []
                for fut, it in futs.items():
                    if fut in pending or fut.result() is not False:
                        kept.append(it)
                return kept if kept else raw
            finally:
                ex.shutdown(wait=False)
        except Exception:
            return raw

    def detailContent(self, ids, *args, **kwargs):
        vid = str(ids[0]) if ids else ""
        if vid.startswith("live_"):
            return self._detail_uncached(vid)
        cached = self._detail_cache.get(vid)
        if cached and time.time() - cached[1] < 300:
            return cached[0]
        result = self._detail_uncached(vid)
        if result.get("list"):
            if len(self._detail_cache) > 200:
                self._detail_cache.clear()
            self._detail_cache[vid] = (result, time.time())
        return result

    def _detail_uncached(self, vid):
        try:
            if vid.startswith("cv_"):
                return self._cv_detail(vid[3:])
            if vid.startswith("pl_"):
                return self._pl_detail(vid[3:])
            if vid.startswith("live_"):
                return self._live_detail(vid[5:])
            if vid.startswith("m_"):
                return self._m_detail(vid[2:])
        except Exception:
            pass
        return {"list": []}

    def _pl_detail(self, playlet_id):
        resp = self._api("/api/app/playlet/play",
                         {"playletId": int(playlet_id)})
        data = resp.get("data") or {}
        pl = data.get("playlet") or {}
        chapters = data.get("chapters") or []
        plays = []
        for ch in chapters:
            url = ch.get("videoUrl") or ""
            if not url:
                continue
            name = "第%s集" % (ch.get("currentEpisode") or len(plays) + 1)
            plays.append("%s$%s" % (name, url))
        if not plays:
            return {"list": []}
        vod = {
            "vod_id": "pl_%s" % playlet_id,
            "vod_name": pl.get("title") or "",
            "vod_pic": self._pic(pl.get("cover") or ""),
            "vod_remarks": "全%d集" % len(plays),
            "vod_year": "",
            "vod_area": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": pl.get("desc") or "",
            "type_name": "短剧",
            "vod_play_from": "涩里番",
            "vod_play_url": "#".join(plays),
        }
        return {"list": [vod]}

    def _live_detail(self, live_id):
        try:
            self._live_list_cache = None
            for x in self._live_list():
                self._live_cache[str(x.get("id"))] = x
        except Exception:
            pass
        it = self._live_cache.get(str(live_id))
        if not it or not it.get("stream"):
            return {"list": []}
        vod = {
            "vod_id": "live_%s" % live_id,
            "vod_name": it.get("username") or "",
            "vod_pic": it.get("snapshot") or it.get("avatarUrl") or _BASE + "/logo.png",
            "vod_remarks": "直播中",
            "vod_year": "",
            "vod_area": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": "",
            "type_name": "直播",
            "vod_play_from": "涩里番",
            "vod_play_url": "直播$%s" % it.get("stream"),
        }
        return {"list": [vod]}

    def _cv_detail(self, video_id):
        resp = self._api("/api/app/comicsvideo/details",
                         {"videoId": int(video_id)})
        data = resp.get("data") or {}
        cd = data.get("comicsData") or {}
        eps = (data.get("episode") or {}).get("mediaInfo") or []
        plays = []
        for i, ep in enumerate(eps):
            url = ep.get("videoUrl") or ""
            if not url:
                continue
            name = ep.get("title") or ("第%d集" % (i + 1))
            name = name.replace("$", " ").replace("#", " ")
            plays.append("%s$%s" % (name, url))
        if not plays:
            return {"list": []}
        tags = cd.get("tags") or []
        vod = {
            "vod_id": "cv_%s" % video_id,
            "vod_name": cd.get("title") or "",
            "vod_pic": self._pic(cd.get("coverImg") or ""),
            "vod_remarks": "全%d集" % len(plays),
            "vod_year": "",
            "vod_area": "",
            "vod_actor": " ".join(cd.get("author") or []),
            "vod_director": "",
            "vod_content": cd.get("desc") or "",
            "type_name": "动漫",
            "vod_play_from": "涩里番",
            "vod_play_url": "#".join(plays),
        }
        if tags:
            vod["vod_class"] = " ".join(t.get("name", "") for t in tags)
        return {"list": [vod]}

    def _m_detail(self, media_id):
        resp = self._api("/api/app/media/play", {"id": int(media_id)})
        info = (resp.get("data") or {}).get("mediaInfo") or {}
        url = info.get("videoUrl") or ""
        if not url:
            return {"list": []}
        title = info.get("title") or ""
        name = title.replace("$", " ").replace("#", " ") or "正片"
        publisher = info.get("publisher") or {}
        vod = {
            "vod_id": "m_%s" % media_id,
            "vod_name": title,
            "vod_pic": self._pic(info.get("coverImg") or ""),
            "vod_remarks": self._fmt_time(info.get("playTime")),
            "vod_year": "",
            "vod_area": "",
            "vod_actor": publisher.get("name") or "",
            "vod_director": "",
            "vod_content": info.get("desc") or "",
            "type_name": "视频",
            "vod_play_from": "涩里番",
            "vod_play_url": "%s$%s" % (name, url),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick=False, pg=1, *args, **kwargs):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        items = []
        try:
            resp = self._api("/api/app/search/details",
                             {"pageSize": 100, "pageNum": pg, "sort": 0,
                              "content": key, "mediaType": 1})
            for it in ((resp.get("data") or {}).get("mediaList") or []):
                items.append(self._m_item(it))
        except Exception:
            pass
        return {"list": items, "page": pg, "pagecount": 9999,
                "limit": len(items) if items else 20, "total": 9999}

    def playerContent(self, flag, id, vipFlags=None, *args, **kwargs):
        if str(id).startswith("http"):
            url = str(id)
            if "master" in url:
                try:
                    text = self._fetch_text(url)
                    variants = [l for l in text.splitlines()
                                if l.startswith("http")]
                    if variants:
                        url = variants[0]
                except Exception:
                    pass
            return {"parse": 0, "url": url,
                    "header": {"User-Agent": _UA, "Referer": _BASE + "/"}}
        token = self._ensure_token()
        api_path = "/api/app/media/m3u8/" + str(id)
        ts = int(time.time())
        nonce = str(uuid.uuid4())
        msg = "%s&%s&&%d&%s" % (token, api_path, ts, nonce)
        sign = hmac.new(_REQ_KEY.encode("utf-8"), msg.encode("utf-8"),
                        hashlib.sha1).hexdigest()
        url = "%s%s?token=%s&timestamp=%d&sign=%s&nonce=%s" % (
            _BASE, api_path, token, ts, sign, nonce)
        return {"parse": 0, "url": url,
                "header": {"User-Agent": _UA, "Referer": _BASE + "/"}}

    def _fetch_cover(self, cover):
        try:
            import threading, http.client
            if self._tls is None:
                self._tls = threading.local()
            conn = getattr(self._tls, "img_conn", None)
            if conn is None:
                host = urllib.parse.urlparse(_IMG).netloc
                conn = http.client.HTTPSConnection(host, timeout=10,
                                                   context=_SSL_CTX)
                self._tls.img_conn = conn
            conn.request("GET", "/" + cover.lstrip("/"),
                         headers={"User-Agent": _UA, "Referer": _BASE + "/",
                                  "Accept-Encoding": "gzip"})
            r = conn.getresponse()
            raw = r.read()
            if r.getheader("Content-Encoding") == "gzip" and raw:
                import gzip
                raw = gzip.decompress(raw)
            if raw:
                return raw
            raise Exception("empty")
        except Exception:
            try:
                self._tls.img_conn.close()
            except Exception:
                pass
            if self._tls is not None:
                self._tls.img_conn = None
        req = urllib.request.Request(
            _IMG + cover,
            headers={"User-Agent": _UA, "Referer": _BASE + "/"})
        with urllib.request.urlopen(req, timeout=15, context=_SSL_CTX) as r:
            return self._read(r)

    def localProxy(self, param, *args, **kwargs):
        try:
            cover = (param or {}).get("url") or ""
            if cover in self._cover_cache:
                return [200, "image/jpeg", self._cover_cache[cover], {}]
            raw = self._fetch_cover(cover)
            if len(raw) > 100:
                head = bytes(b ^ _IMG_KEY[i % len(_IMG_KEY)]
                             for i, b in enumerate(raw[:100]))
                raw = head + raw[100:]
            if len(self._cover_cache) > 1500:
                self._cover_cache.clear()
            self._cover_cache[cover] = raw
            return [200, "image/jpeg", raw, {}]
        except Exception:
            return [404, "text/plain", b"", {}]
