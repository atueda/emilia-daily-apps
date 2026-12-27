# 音波ラボ (WaveLab Mini)

音を部品から合成し、混ぜて、整えて、測る、標準ライブラリだけの音声処理パイプラインです。下はサンプル設定（ド・ミ・ソの和音＋小さなノイズ）での実際の実行結果です。

![音波ラボの実行例。波形とスペクトル、ピーク0.73078、RMS 0.268408、卓越周波数330Hz](../../assets/wave-lab.svg)

## レシピ

1. 目的: 複数の波形トラックを合成→混合→包絡→フィルタ→増幅まで通し、最後に数値で測って「どんな音か」を言えるようにする。
2. 入力と保存: JSON設定1つ。例 `{"sample_rate":8000,"duration_sec":1.0,"tracks":[{"type":"sine","freq":261.63,"amp":0.3,"start":0.0,"duration":1.0},{"type":"noise","amp":0.03,"seed":7}],"envelope":{"attack":0.05,"release":0.2},"filter_alpha":0.9,"master_gain":0.9}`。typeは sine/square/triangle/noise、ampは0〜1、noiseはseedで再現可能。出力は sound.wav（16bit PCM）、report.json、waveform.svg、spectrum.svg。
3. 計算: トラックは start/duration の窓の中だけ鳴る。包絡は attack で線形に立ち上げ、release で線形に落とす（両端は0）。フィルタは一次ローパス `y = y + alpha*(x-y)`（alpha=1で素通し、小さいほど高音が落ちる）。解析は peak、RMS=√(平均(x²))、DC平均、|x|≥1.0 のクリップ数、ゼロ交差数。スペクトルは平均を引いて Hann 窓をかけた素朴な DFT で、既定10Hz刻み・2000Hzまで、最大の山を卓越周波数とする。扱わない: 実時間録音・マイク入力、FFT（速さより読みやすさ優先）、ステレオ、MP3等の圧縮形式。
4. 出力の構成: WAVが音そのもの、report.jsonが測定値、waveform.svgは最小/最大バケットの波形、spectrum.svgは周波数ごとの大きさの棒。
5. 定期実行・通知: なし（呼ばれた時だけ動く）。
6. 安全境界: ローカルのJSONを読むだけ。録音しない、外部送信なし、個人情報は入れない。長さは最大10秒、サンプルレートは1000〜48000に制限。
7. そのまま使える依頼文: 「Python標準ライブラリだけで、JSON設定の波形トラック（正弦/矩形/三角/ノイズ、開始と長さ指定）を合成して混ぜ、attack/releaseの包絡と一次ローパスをかけ、16bit WAVと、peak/RMS/クリップ数/卓越周波数（DFT）のJSON報告と波形・スペクトルのSVGを出す道具を作って」
8. テスト: 正弦波のRMS=A/√2、矩形波のRMS=A、三角波の範囲、無音、卓越周波数440/880、開始オフセットの無音区間、包絡の両端0、ローパスで3000Hzが半分以下に減衰、ゲイン過大でクリップ検出、ノイズのseed再現/相違、WAV往復（フレーム数・レート・幅）、空トラック/未知type/alpha=0のエラー、空入力は未測定。`python3 -m unittest test_wave_lab`（18件）。

## 使い方

```sh
python3 wave_lab.py sample.json --out out
```

サンプル実測: 8000サンプル、peak 0.73078、RMS 0.268408、クリップ0件、卓越周波数 330Hz（入力329.63Hzを10Hz刻みで捉えたもの）。
