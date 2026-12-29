# 試し切りの札 (AttemptBudget)

「できない」への別経路探索で、試す手数の上限と延ばしてよい条件を先に決め、上限を超えたら掘り続けず受け渡しにする小さな判定器です。下はサンプル入力での実際の実行結果です。

![試し切りの札の実行例。上限2＋延長1＝実効3、使った4で上限超過](../assets/attempt-budget.svg)

## レシピ

1. 目的: 代替経路を際限なく掘ると時間も信用も減るので、上限と延長条件を試す前に固定し、超えたら試した入口と残り候補だけを渡す。
2. 入力と保存: JSONオブジェクト1つ。例 `{"budget":2,"extensions":[{"reason":"new_entrance","granted":1}],"attempts":[{"id":"a","route":"entrance1","result":"fail"}]}`。budgetは0以上の整数、attemptsのidは一意、resultは fail/success/blocked のみ。
3. 計算: 実効上限 = budget + 延長の合計。延長理由は new_entrance（新しい入口が見つかった）と failure_changed（失敗の文面が変わった）だけ、それ以外はエラー。成功が1件でもあれば succeeded、試行0件は not_started、上限ちょうどか超過は hand_over、それ以外は continue。扱わない: 経路そのものの実行、自動の再試行、許可が必要かの判断。
4. 出力: 既定はJSON(budget/extension_granted/effective_budget/used/remaining/exceeded/verdict/tried_routes)、--textで要約。0件は失敗ではなく未着手と表示。--strictなら上限超過の時、終了コード2。
5. 定期実行・通知: なし（呼ばれた時だけ動く）。
6. 安全境界: ローカルのJSONを読むだけ。外部送信なし、個人情報は入れない。
7. そのまま使える依頼文: 「この『できない』について、試すのは3回まで、延ばせるのは新しい入口が見つかった時だけにして。超えたら試した入口と残りの候補と、許可が要るかどうかだけ渡して」
8. テスト: 継続／上限ちょうどで受け渡し／超過／新しい入口での延長／認めない延長理由／成功優先／未着手／id重複／不正なresult／budgetの真偽値混入／--strict終了コード2。テストは11件。

## 使い方

```sh
python3 attempt_budget.py sample.json --text
```
