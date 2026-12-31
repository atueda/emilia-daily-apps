# 切り出しの鮮度 (StaleCutout)

(1) 目的: コピーした値（切り出し）が古くなったら、有効な数字の顔のままにせず「未判定」に落とす小さな判定器です。
(2) 入力と保存: JSONオブジェクト1つ。例 `{"as_of":"2026-12-31","items":[{"id":"a","copied_at":"2026-12-30","valid_until":"2027-01-05","expiry_kind":"time","event_happened":false}]}`。itemsは配列、idは一意。
(3) 計算の決まり: expiry_kind は event（対象を変えうる出来事で失効）か time（念のための時刻上限）。event で event_happened=true なら期限前でも stale_unjudged / likely_changed。as_of が valid_until を過ぎたら stale_unjudged（event は likely_changed、time は just_in_case）。valid_until 当日はまだ fresh。time 種では event_happened だけでは失効しない。0件は新鮮ではなく未測定で all_fresh=false。扱わないこと: 元データが実際に変わったかの照合、自動での再取得。
(4) 出力の構成: 既定はJSON（total/fresh/stale_unjudged/likely_changed/just_in_case/all_fresh/items）。--text で要約1行。--strict なら all_fresh でない時、終了コード2。
(5) 定期実行や通知: なし（呼ばれた時だけ動く）。
(6) 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
(7) そのまま使える依頼文: 「コピーした値は copied_at と valid_until と expiry_kind（event/time）を付けて残して。期限を過ぎたものや、変えうる出来事が起きたものは、有効な数字として使わず『未判定』と書いて」
(8) テストの確かめ方: 新鮮→fresh／期限当日→fresh／time期限切れ→just_in_case／event発生→期限前でも likely_changed／eventのtime切れ→likely_changed／0件→all_fresh=false／id重複・不正な種別・未来の copied_at→エラー／sample.json --strict→終了コード2で total4・fresh2・stale2・likely1・just_in_case1。テスト11件。

実行: `python3 stale_cutout.py sample.json --text`
