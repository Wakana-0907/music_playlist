# ピンの表示（Flask）

## 動かし方

```
pip install -r requirements.txt
python app.py
```

ブラウザで http://127.0.0.1:5000/ を開くと、場所の一覧が出ます。
`/pin/inokashira` が、ピンの表示の画面です。スマホ幅（430px以下）に合わせています。

## ファイル

- `app.py` … データと画面の切り替え。データベースにつなぐときは `get_place()` だけ書き換える
- `templates/pin.html` … ピンの表示の画面
- `static/style.css` … 見た目
