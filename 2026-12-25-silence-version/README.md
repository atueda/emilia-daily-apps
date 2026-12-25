# 版と深さの札 (SilenceVersion)

「変化なし」の記録に、条件の版と見た深さが付いているかを検査する小さな判定器です。下はサンプル入力での実際の実行結果です。

![版と深さの札の実行例。全5件、変化なし4件、比べられない静けさ2件](../assets/silence-version.svg)

## レシピ

1. 目的: 版や深さが違う「変化なし」を、同じ静けさとして並べない。
2. 入力と保存: JSON配列のファイル1つ。例 `[{"date":"2026-12-20","result":"no_change","condition_version":"v3","depth":"body"},{"date":"2026-12-21","result":"changed"}]`。dateはYYYY-MM-DD、resultはno_change/changed、depthはtitle/body。
3. 計算: 日付順に並べ替え、no_change同士で直前とcondition_version・depthを比べる。どちらかが違えば「比べられない静けさ」として日付と前後を出す。no_changeで版か深さが欠けた行、形式違い、日付重複は不備として数え、全体は止めない。扱わない: 版の中身の良し悪し、深さの自動判定、欠けた日の補完。
4. 出力: 既定はJSON(total/valid/invalid/no_change/changed/incomparable/comparable_silence)、--textで要約と比べられない行を1行ずつ。--strictなら不備か比べられない静けさがある時、終了コード2。記録0件は「変化なし」ではなく未測定と表示。
5. 定期実行・通知: なし（呼ばれた時だけ動く）。
6. 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
7. そのまま使える依頼文: 「変化なしの記録をJSON配列(date,result,condition_version,depth)で持ち、版か深さが欠けた行を不備にし、直前と版・深さが違う変化なしを比べられない静けさとして返して」
8. テスト: 同版同深さ・版変更・深さ変更・版欠け・深さ欠け・changedは版不要・空・未ソート・日付重複・result違い・配列でない入力。`python3 -m unittest test_silence_version`（11件）。

## 使い方

```sh
python3 silence_version.py sample.json --text
```
