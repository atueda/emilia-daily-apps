# 周期境目の札 (PeriodBoundary)

(1) 目的: 境目（年・月・週・日の切り替わり）は周期ごとに別々に来るので、初回チェックが全部終わるまで境目姿勢を続けるための小さな判定器です。
(2) 入力と保存: JSONオブジェクト1つ。例 `{"items":[{"period":"daily","is_first_run":true,"compared_prev":true,"expected_runs":1,"actual_runs":1}]}`。period は daily/weekly/monthly/yearly のいずれかで、各周期は最大1件。
(3) 計算の決まり: is_first_run=true かつ compared_prev=true なら boundary_ok、is_first_run=true で未照合なら boundary_missing、初回でなければ normal。expected_runs と actual_runs が違えば count_mismatch。姿勢終了 posture_done は、記録が1件以上あり、境目漏れ0かつ件数不一致0の時だけ true。0件は通過ではなく未測定で posture_done=false。扱わないこと: 前周期の値そのものの照合、スケジュール実行。
(4) 出力の構成: 既定はJSON（total/boundary_ok/boundary_missing/count_mismatch/posture_done/items）。--text で要約1行。--strict なら posture_done でない時、終了コード2。
(5) 定期実行や通知: なし（呼ばれた時だけ動く）。
(6) 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
(7) そのまま使える依頼文: 「境目は周期ごとに別々に来るものとして、日次・週次・月次・年次の初回を別々に記録して。初回は前周期の最後の値と照合し、実行回数の予定と実際も合わせて、全部の初回が済むまで境目扱いを続けて」
(8) テストの確かめ方: 初回＋照合済み→boundary_ok／初回＋未照合→boundary_missing／初回でない→normal／件数不一致→posture_done=false／0件→posture_done=false／周期重複・不正な周期・非bool・負の回数→エラー／sample.json --strict→終了コード2で total4・boundary_ok3・boundary_missing1・count_mismatch1。テスト11件。

実行: `python3 period_boundary.py sample.json --text`
