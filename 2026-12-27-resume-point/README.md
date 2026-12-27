# 再開点の札 (ResumePoint)

長い作業を止める時に、済み／未確認／繰り返してはいけないを分けて残した断点JSONを検査する小さな判定器です。下はサンプル入力での実際の実行結果です。

![再開点の札の実行例。全4件、済み1件、未確認2件、繰り返してはいけない1件](../assets/resume-point.svg)

## レシピ

1. 目的: 止めた作業を再開する時に、済んだものを繰り返さず、未確認から始められるようにする。
2. 入力と保存: JSONオブジェクト1つ。例 `{"task":"sample-report","stopped_on":"2026-12-27","review_by":"2026-12-30","items":[{"name":"collect","status":"done"},{"name":"verify-total","status":"unconfirmed"},{"name":"send-mail","status":"must_not_rerun","note":"already sent once"}]}`。statusは done / unconfirmed / must_not_rerun の3つだけ。nameは一意。
3. 計算: 区分ごとに数え、再開対象は unconfirmed だけを入力順で返す。must_not_rerun には note(理由)が必須で、理由なしの禁止はエラー。review_by は必須で stopped_on より前はエラー。基準日(--as-of)が review_by を過ぎていたら overdue。期限ちょうどの日はまだ過ぎていない。扱わない: 項目同士の依存関係、自動の再開実行。
4. 出力: 既定はJSON(task/total/counts/resume_from/stopped_on/review_by/overdue/days_until_review)、--textで要約。0件は正常ではなく未測定と表示。--strictなら未確認があるか期限を過ぎた時、終了コード2。
5. 定期実行・通知: なし（呼ばれた時だけ動く）。
6. 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
7. そのまま使える依頼文: 「長い作業を止める時は、項目を done / unconfirmed / must_not_rerun に分けてJSONで残して。must_not_rerun には理由を付け、見直し期限 review_by も入れて。再開は unconfirmed からだけにして」
8. テスト: 三区分の集計と再開順・空は0件・名前の重複・不正なstatus・理由なしの禁止・期限が停止日より前・期限過ぎ・期限ちょうどは未超過・期限の欠け・名前の欠け。テストは11件。

## 使い方

```sh
python3 resume_point.py sample.json --as-of 2026-12-27 --text
```
