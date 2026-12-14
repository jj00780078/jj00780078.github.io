# 【晨瑞黑科】编写测试，仅供学习测试
# -*- coding: utf-8 -*-
# 悠看 FongMi / TVBox Python 爬虫
# 站点：https://uukan.cc
#
# 站点说明：
# 1. 前台是 JS 渲染，真实数据全在 /api/index.php?action=xxx 这组 JSON 接口里，
#    列表 list / 搜索 search / 详情 detail / 首页 home_sections / 榜单 rank。
# 2. 详情接口 sources[] 里每条线路带 eps[]，每集有真实地址：
#    - mode=close/local 多为直连 m3u8
#    - mode=auto 走 /api/m3u8_proxy.php?url=<base64 m3u8>，该代理必须带站点 Referer，
#      否则 403；脚本会先校验代理，不可用就解 base64 直连。
import re
import json
import time
import random
import base64
import urllib.parse
import urllib.request
import ssl

from base.spider import Spider as BaseSpider

SITE = "https://uukan.cc"
UA = ("Mozilla/5.0 (Linux; Android 12; SM-G9750) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36")
TIMEOUT = 12
PAGE_SIZE = 35

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "连续剧"},
    {"type_id": "3", "type_name": "综艺"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "20", "type_name": "短剧"},
    {"type_id": "39", "type_name": "影视解说"},
    {"type_id": "rank", "type_name": "排行榜"},
]

AREAS = [
    "大陆", "香港", "台湾", "美国", "日本", "韩国", "英国", "法国", "德国", "印度",
    "泰国", "丹麦", "瑞典", "巴西", "加拿大", "俄罗斯", "意大利", "比利时", "爱尔兰",
    "西班牙", "澳大利亚", "其他"
]
YEARS = ["2026", "2025", "2024", "2023", "2022", "2021", "2020",
         "10年代", "00年代", "90年代", "80年代", "更早"]
LANGS = ["国语", "粤语", "英语", "日语", "韩语", "法语", "德语", "泰语", "印度语", "菲律宾", "其他"]
ORDERS = [("", "最新"), ("rec", "推荐"), ("hits", "最热"), ("score", "评分")]


def _opts(values):
    return [{"n": "全部", "v": ""}] + [{"n": v, "v": v} for v in values]


def _filters():
    return [
        {"key": "area", "name": "地区", "init": "", "value": _opts(AREAS)},
        {"key": "year", "name": "年份", "init": "", "value": _opts(YEARS)},
        {"key": "lang", "name": "语言", "init": "", "value": _opts(LANGS)},
        {"key": "order", "name": "排序", "init": "", "value": [{"n": n, "v": v} for v, n in ORDERS]},
    ]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "悠看"
        self.siteUrl = SITE
        self.host = SITE
        self._ctx = ssl.create_default_context()
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE

    # ---------------- 基础 ----------------

    def init(self, extend=""):
        host = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or "")
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                host = text
            elif text.startswith("{"):
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        host = str(data.get("host") or "")
                except Exception:
                    host = ""
        self.host = host.rstrip("/") if host.startswith("http") else SITE
        self.siteUrl = self.host
        return None

    def destroy(self):
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def _headers(self, referer=None):
        return {
            "User-Agent": UA,
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": "identity",
            "Referer": referer or (self.host + "/"),
        }

    def _fetch_text(self, url, referer=None):
        target = url if "_r=" in url else ("%s%s_r=%d" % (url, "&" if "?" in url else "?", int(time.time() * 1000)))
        try:
            text = self.fetch(target, headers=self._headers(referer), timeout=TIMEOUT)
            if isinstance(text, str) and text.strip():
                return text
        except Exception:
            pass
        try:
            req = urllib.request.Request(target, headers=self._headers(referer))
            resp = urllib.request.urlopen(req, timeout=TIMEOUT, context=self._ctx)
            return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _api(self, action, query=""):
        url = "%s/api/index.php?action=%s" % (self.host, action)
        if query:
            url += "&" + query
        text = self._fetch_text(url)
        if not text:
            return None
        try:
            data = json.loads(text)
        except Exception:
            return None
        if isinstance(data, dict) and data.get("code") == 0:
            return data.get("data")
        return None

    def _pic(self, url):
        raw = str(url or "").strip()
        if not raw:
            return ""
        if raw.startswith("//"):
            return "https:" + raw
        if raw.startswith("/"):
            return self.host + raw
        return raw

    def _to_item(self, vod):
        name = str(vod.get("name") or "").strip()
        name = re.sub(r"<[^>]+>", "", name)
        if not name:
            return None
        remark = str(vod.get("remark") or "").strip()
        if not remark:
            parts = [str(vod.get("year") or "").strip(), str(vod.get("area") or "").strip()]
            remark = " · ".join([p for p in parts if p])
        return {
            "vod_id": str(vod.get("id") or ""),
            "vod_name": name,
            "vod_pic": self._pic(vod.get("pic")),
            "vod_remarks": remark,
        }

    def _list_result(self, data, page, limit=PAGE_SIZE):
        if not isinstance(data, dict):
            return {"list": [], "page": page, "pagecount": 1, "limit": limit, "total": 0}
        items = []
        seen = set()
        for vod in data.get("list") or []:
            item = self._to_item(vod)
            if item and item["vod_id"] not in seen:
                seen.add(item["vod_id"])
                items.append(item)
        try:
            pages = int(data.get("pages") or 0)
        except Exception:
            pages = 0
        if pages < 1:
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
            pages = max(1, (total + limit - 1) // limit) if total else 1
        return {
            "list": items,
            "page": page,
            "pagecount": max(pages, page),
            "limit": limit,
            "total": int(data.get("total") or 0),
        }

    @staticmethod
    def _page_no(pg):
        try:
            page = int(str(pg))
        except Exception:
            page = 1
        return page if page > 0 else 1

    # ---------------- 目录 ----------------

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in CLASSES]}
        if filter:
            rows = _filters()
            result["filters"] = {
                "1": [dict(r) for r in rows],
                "2": [dict(r) for r in rows],
                "3": [dict(r) for r in rows],
                "4": [dict(r) for r in rows],
                "20": [dict(r) for r in rows],
                "39": [dict(r) for r in rows],
            }
        return result

    def homeVideoContent(self):
        data = self._api("home_sections")
        items = []
        seen = set()
        for section in data or []:
            for vod in section.get("list") or []:
                item = self._to_item(vod)
                if item and item["vod_id"] not in seen:
                    seen.add(item["vod_id"])
                    items.append(item)
        if not items:
            items = self._list_result(self._api("list", "tid=1&page=1&size=%d" % PAGE_SIZE), 1)["list"]
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_no(pg)
        tid = str(tid or "")
        ext = extend if isinstance(extend, dict) else {}

        if tid == "rank":
            data = self._api("rank", "type=latest&page=%s" % page)
            return self._list_result(data, page)

        if tid not in ("1", "2", "3", "4", "20", "39"):
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

        query = "tid=%s&page=%s&size=%s" % (tid, page, PAGE_SIZE)
        if ext.get("area"):
            query += "&area=" + urllib.parse.quote(str(ext["area"]), safe="")
        if ext.get("year"):
            query += "&year=" + urllib.parse.quote(str(ext["year"]), safe="")
        if ext.get("lang"):
            query += "&lang=" + urllib.parse.quote(str(ext["lang"]), safe="")
        if ext.get("order"):
            query += "&order=" + urllib.parse.quote(str(ext["order"]), safe="")
        return self._list_result(self._api("list", query), page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_no(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}
        query = "kw=%s&page=%s&size=20" % (urllib.parse.quote(keyword, safe=""), page)
        return self._list_result(self._api("search", query), page, 20)

    # ---------------- 详情 ----------------

    def _detail(self, vid):
        data = self._api("detail", "id=%s" % vid)
        if not isinstance(data, dict):
            raise RuntimeError("详情获取失败")
        name = re.sub(r"<[^>]+>", "", str(data.get("name") or "")).strip()
        if not name:
            raise RuntimeError("未找到该视频")

        sources = data.get("sources") or []
        froms = []
        plays = []
        for si, src in enumerate(sources):
            eps = src.get("eps") or []
            if not eps:
                continue
            line_name = str(src.get("name") or ("线路%d" % (si + 1))).strip()
            eps_out = []
            for ei, ep in enumerate(eps):
                ep_name = str(ep.get("name") or ep.get("num") or "").strip()
                if not ep_name:
                    ep_name = "第%d集" % (ei + 1)
                eps_out.append("%s$%s,%s,%s" % (ep_name.replace("$", ""), vid, si, ei))
            froms.append(line_name)
            plays.append("#".join(eps_out))

        # 兜底：sources 为空时用 play_from / play_url
        if not froms:
            play_from = str(data.get("play_from") or "").split("$$$")
            play_url = str(data.get("play_url") or "").split("$$$")
            for idx, seg in enumerate(play_url):
                eps = []
                for ep in str(seg).split("#"):
                    if "$" not in ep:
                        continue
                    ep_name, ep_url = ep.split("$", 1)
                    eps.append("%s$%s" % (ep_name, ep_url))
                if eps:
                    froms.append(play_from[idx] if idx < len(play_from) else ("线路%d" % (idx + 1)))
                    plays.append("#".join(eps))

        actors = str(data.get("actors") or "").replace(",", "、")
        vod = {
            "vod_id": str(data.get("id") or vid),
            "vod_name": name,
            "vod_pic": self._pic(data.get("pic")),
            "vod_bg": self._pic(data.get("pic_slide") or data.get("pic")),
            "vod_year": str(data.get("year") or ""),
            "vod_area": str(data.get("area") or ""),
            "vod_actor": actors,
            "vod_director": str(data.get("director") or ""),
            "vod_remarks": str(data.get("remark") or data.get("state") or "悠看"),
            "vod_content": str(data.get("content") or data.get("local_content") or "").strip(),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(plays),
        }
        type_name = str(data.get("type_name") or "").strip()
        if type_name:
            vod["vod_class"] = type_name
            vod["type_name"] = type_name
        return {"list": [vod]}

    def detailContent(self, ids):
        result = []
        for vid in ids or []:
            vid = re.sub(r"\D", "", str(vid))
            if not vid:
                continue
            try:
                result.extend(self._detail(vid).get("list", []))
            except Exception:
                continue
        return {"list": result}

    # ---------------- 播放 ----------------

    @staticmethod
    def _proxy_decode(url):
        """/api/m3u8_proxy.php?url=<base64> -> 真实 m3u8"""
        try:
            query = urllib.parse.urlsplit(url).query
            params = urllib.parse.parse_qs(query)
            raw = (params.get("url") or [""])[0]
            if not raw:
                return ""
            raw = raw.strip()
            pad = "=" * (-len(raw) % 4)
            real = base64.b64decode(raw + pad).decode("utf-8", "ignore").strip()
            return real if real.startswith("http") else ""
        except Exception:
            return ""

    def _m3u8_ok(self, url):
        try:
            headers = {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Accept": "*/*",
                "Range": "bytes=0-1024",
            }
            req = urllib.request.Request(url, headers=headers)
            resp = urllib.request.urlopen(req, timeout=TIMEOUT, context=self._ctx)
            head = resp.read(1024).decode("utf-8", "ignore")
            return resp.status in (200, 206) and "#EXTM3U" in head
        except Exception:
            return False

    def playerContent(self, flag, id, vipFlags):
        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}

        # 直接是地址（play_from/play_url 兜底出来的）
        if raw.startswith("http"):
            return {"parse": 0, "url": raw, "header": headers}

        parts = raw.split(",")
        if len(parts) != 3:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        vid, si, ei = parts
        try:
            si = int(si)
            ei = int(ei)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}

        data = self._api("detail", "id=%s" % vid)
        if not isinstance(data, dict):
            return {"parse": 0, "url": "", "msg": "播放信息获取失败"}

        sources = data.get("sources") or []
        if si < 0 or si >= len(sources):
            return {"parse": 0, "url": "", "msg": "线路不存在"}
        src = sources[si]
        eps = src.get("eps") or []
        if ei < 0 or ei >= len(eps):
            return {"parse": 0, "url": "", "msg": "剧集不存在"}

        ep_url = str(eps[ei].get("url") or "").strip()
        if not ep_url:
            return {"parse": 0, "url": "", "msg": "该集无地址"}

        # 站内代理地址：优先走代理（可跳广告），失败则解 base64 直连
        if ep_url.startswith("/"):
            proxy_url = self.host + ep_url
            if "/api/m3u8_proxy.php" in ep_url:
                if self._m3u8_ok(proxy_url):
                    return {"parse": 0, "url": proxy_url, "header": headers}
                real = self._proxy_decode(ep_url)
                if real:
                    return {"parse": 0, "url": real, "header": headers}
                return {"parse": 1, "playUrl": "", "url": proxy_url, "header": headers}
            return {"parse": 0, "url": proxy_url, "header": headers}

        if ep_url.startswith("http"):
            return {"parse": 0, "url": ep_url, "header": headers}

        return {"parse": 0, "url": "", "msg": "地址格式不支持"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""
