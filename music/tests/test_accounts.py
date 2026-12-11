# このファイルの役割：ログイン用のアカウントの保存（music/accounts.py）が正しく動くか確かめるテスト。
#   実行方法：リポジトリのフォルダ（music_playlist）で `pytest music` と入力する。

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from music import accounts  # noqa: E402


def test_create_and_verify(tmp_path):
    db = tmp_path / "test.db"
    assert accounts.create_user("wakana", "secret", db) is True
    assert accounts.verify_user("wakana", "secret", db) is True
    assert accounts.verify_user("wakana", "wrong", db) is False
    assert accounts.verify_user("nobody", "secret", db) is False


def test_duplicate_and_empty_ids_are_refused(tmp_path):
    db = tmp_path / "test.db"
    assert accounts.create_user("wakana", "a", db) is True
    assert accounts.create_user("wakana", "b", db) is False
    assert accounts.create_user("  ", "a", db) is False
    assert accounts.create_user("kai", "", db) is False


def test_password_is_not_stored_as_plain_text(tmp_path):
    import sqlite3

    db = tmp_path / "test.db"
    accounts.create_user("wakana", "secret", db)
    stored = sqlite3.connect(db).execute("SELECT password FROM users").fetchone()[0]
    assert "secret" not in stored
    # 同じパスワードでも、ユーザーごとに保存される値が違う（salt が違う）
    accounts.create_user("kai", "secret", db)
    values = [row[0] for row in sqlite3.connect(db).execute("SELECT password FROM users")]
    assert values[0] != values[1]


def test_profile_is_none_until_saved_then_returns_genres(tmp_path):
    db = tmp_path / "test.db"
    accounts.create_user("wakana", "secret", db)
    assert accounts.get_profile("wakana", db) is None
    accounts.save_profile("wakana", "a@example.com", "女性", "20代", ["J-POP", "ロック"], db)
    assert accounts.get_profile("wakana", db) == {
        "email": "a@example.com", "gender": "女性", "age_group": "20代", "genres": ["J-POP", "ロック"],
    }


def test_pins_are_saved_per_user_and_can_be_deleted(tmp_path):
    db = tmp_path / "test.db"
    accounts.create_user("wakana", "a", db)
    accounts.create_user("kai", "b", db)
    first = accounts.add_pin("wakana", "江ノ島の海", 35.30, 139.48, song_id="s003", title="江ノ島エスカー", artist="ASIAN KUNG-FU GENERATION", path=db)
    accounts.add_pin("wakana", "  ", 35.0, 139.0, title="自分で入れた曲", artist="自分", path=db)
    accounts.add_pin("kai", "別の人のピン", 34.0, 135.0, path=db)

    mine = accounts.list_pins("wakana", db)
    assert [pin["name"] for pin in mine] == ["マイピン", "江ノ島の海"]          # 名前が空なら「マイピン」。新しいものが先
    assert accounts.get_pin("wakana", first, db)["song_id"] == "s003"
    assert accounts.get_pin("kai", first, db) is None                             # 他の人のピンは見えない
    assert accounts.delete_pin("kai", first, db) is False                         # 他の人のピンは消せない
    assert accounts.delete_pin("wakana", first, db) is True
    assert [pin["name"] for pin in accounts.list_pins("wakana", db)] == ["マイピン"]
