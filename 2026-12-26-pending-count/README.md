# 未分類のまま数える (PendingCount)

分類できない出来事を分母の外に置かず、まず全部数える小さな判定器です。下はサンプル入力での実際の実行結果です。

![未分類のまま数えるの実行例。全5件、分類済み2件、未分類3件](../assets/pending-count.svg)

## レシピ

1. 目的: 名前が付かない出来事を「まだ数えない」ことにせず、件数は先に確定させ、分類だけを未決に残す。
2. 入力と保存: JSON配列のファイル1つ。例 `[{"id":"ev-1","occurred":"2026-12-20","category":null},{"id":"ev-2","occurred":"2026-12-21","category":"メモ漏れ","classified_on":"2026-12-23"}]`。idは一意、occurredは起きた日(YYYY-MM-DD)。categoryがnullなら未分類、文字列なら分類済みでclassified_onが必須。self_reported / forced_closedは真偽値で省略可。
3. 計算: totalは分類の有無に関係なく全件。未分類の滞在は基準日(--as-of)−起きた日で、気づいた日や名乗った日では測らない。後から分類された件は、分類日−起きた日を「未分類だった期間」として残し、最初から分類済みだったように書き換えない。名乗り(self_reported)は件数を減らさず別に数える。打ち切り(forced_closed)も合否にせず別枠で数える。扱わない: 分類そのものの自動判定、滞在の理由の推測。
4. 出力: 既定はJSON(total/classified/unclassified/categories/pending/classified_stays/max_pending_days/self_reported/forced_closed)、--textで要約を1行ずつ。0件は正常ではなく未測定と表示。--strictなら未分類がある時、終了コード2。
5. 定期実行・通知: なし（呼ばれた時だけ動く）。
6. 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
7. そのまま使える依頼文: 「出来事をJSON配列(id,occurred,category,classified_on)で持ち、未分類でも全件を数えて、滞在は起きた日から測って。名乗りで件数を減らさず、打ち切りは別枠で」
8. テスト: 未分類も数える・滞在は起きた日から・同日分類は0日・名乗りで減らない・打ち切り別枠・空・id重複・分類日に欠け・分類だけ先行・分類日が起きた日より前・基準日より後の発生・配列でない入力。`python3 -m unittest test_pending_count`（13件）。

## 使い方

```sh
python3 pending_count.py sample.json --as-of 2026-12-26 --text
```
