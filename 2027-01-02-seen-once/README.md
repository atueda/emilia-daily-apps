# 初見の札 (SeenOnce)

(1) 目的: 始まる前の「いない」と終わった後の「いない」は見た目が同じなので、一度でも見たことがあるか（握手）で分ける小さな判定器です。
(2) 入力と保存: JSONオブジェクト1つ。例 `{"items":[{"name":"alpha","seen_ever":true,"present_now":false,"claim":"ended"}]}`。claim は "" / "ended" / "present" のいずれか（省略可）。
(3) 計算の決まり: present_now=true なら present、present_now=false かつ seen_ever=true なら ended_candidate、両方 false なら not_started。claim="ended" は ended_candidate の時だけ claim_ok、それ以外は claim_rejected（＝一度も見ていない対象を「終わった」とは言わない）。claim="present" は present の時だけ claim_ok。0件は通過ではなく未測定で all_claims_ok=false。扱わないこと: 対象の実在そのものの監視、時刻による自動判定。
(4) 出力の構成: 既定はJSON（total/present/ended_candidate/not_started/claim_rejected/measured/all_claims_ok/items）。--text で要約1行＋対象ごとの1行。--strict なら all_claims_ok でない時、終了コード2。
(5) 定期実行や通知: なし（呼ばれた時だけ動く）。
(6) 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
(7) そのまま使える依頼文: 「『いない』を判定する前に、その対象を一度でも見たことがあるかを記録して。見たことがない不在は『まだ始まっていない』、見た後の不在だけを『終わった候補』にして」
(8) テストの確かめ方: present→present／見た後の不在→ended_candidate／見たことのない不在→not_started／握手なしの ended 主張→claim_rejected／握手ありの ended 主張→claim_ok／0件→measured=false／非bool・不正なclaim→エラー／sample.json --strict→終了コード2で total4・present1・ended_candidate1・not_started2・claim_rejected1。テスト11件。

実行: `python3 seen_once.py sample.json --text`
