# 担当：音楽×地図の接続
# このファイルの役割：インターネットから JSON を取ってくる共通の道具。
#   各サイトの利用規約・回数制限を守るため、次のことを必ず行う。
#     - User-Agent（だれが使っている道具か）を付ける
#     - 同じサイトには間隔をあけて聞きに行く（1秒以上。iTunes は3秒）
#     - 結果を cache フォルダに保存し、同じ URL は2回目からネットにつながない
#   cache フォルダは Git に登録しない（music/.gitignore）。

import hashlib
import json
import os
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
USER_AGENT = "music-playlist-tag-tool/0.1 (student project; https://github.com/Wakana-0907/music_playlist)"

# サイトごとの最低間隔（秒）。書いていないサイトは DEFAULT_INTERVAL
DEFAULT_INTERVAL = 1.0
INTERVALS = {"itunes.apple.com": 3.0}
TIMEOUT_SECONDS = 60
RETRIES = 3          # 時間切れ・通信エラーのときに、何回までやり直すか
RETRY_WAIT = 10.0    # やり直す前に待つ秒数（回数に応じて長くする）


def _open_url(url):
    """
    何をする関数か：URL を開いて、返ってきた本文を文字列で返す（本当にネットにつなぐ部分）。
    引数：url … 開く URL
    戻り値：本文の文字列
    """
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode("utf-8")


class Fetcher:
    """
    キャッシュと間隔の管理をしながら JSON を取ってくる道具。
    テストでは open_url・sleep・clock を偽物に差し替え、ネットにつながずに確かめる。
    """

    def __init__(self, cache_dir=CACHE_DIR, open_url=_open_url, sleep=time.sleep, clock=time.monotonic):
        """
        引数：
            cache_dir … 結果を保存するフォルダ（None ならキャッシュしない）
            open_url  … URL → 本文の文字列 を返す関数
            sleep, clock … 待つ関数・今の時刻を返す関数（テストで差し替える）
        """
        self.cache_dir = cache_dir
        self.open_url = open_url
        self.sleep = sleep
        self.clock = clock
        self.last_access = {}
        self.network_calls = 0

    def _cache_path(self, url):
        name = hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json"
        return os.path.join(self.cache_dir, name)

    def get_json(self, url):
        """
        何をする関数か：URL の JSON を取ってくる。キャッシュにあればそれを使い、無ければ間隔をあけて聞きに行く。
        引数：url … 開く URL
        戻り値：辞書（JSON を読み込んだもの）
        """
        if self.cache_dir:
            path = self._cache_path(url)
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    return json.load(f)

        host = urlparse(url).netloc
        interval = INTERVALS.get(host, DEFAULT_INTERVAL)
        last = self.last_access.get(host)
        if last is not None:
            wait = interval - (self.clock() - last)
            if wait > 0:
                self.sleep(wait)
        for attempt in range(1, RETRIES + 1):
            try:
                text = self.open_url(url)
                break
            except (OSError, ValueError):
                # OSError には時間切れ（TimeoutError）や通信エラー（URLError）が含まれる
                if attempt == RETRIES:
                    raise
                self.sleep(RETRY_WAIT * attempt)
        self.last_access[host] = self.clock()
        self.network_calls += 1
        data = json.loads(text)

        if self.cache_dir:
            os.makedirs(self.cache_dir, exist_ok=True)
            with open(self._cache_path(url), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        return data

    __call__ = get_json
