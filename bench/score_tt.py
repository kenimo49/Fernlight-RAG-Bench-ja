"""run_local.py の結果の採点。score.py と同じ規則に、断りの言い方を 3 つ足す (どの構成にも同じに効く)。

LSLM-1 は答えが無いと "I could not find it in the enabled knowledge packs" と断るよう学習されている。
和訳すると「見つかりませんでした」になるが、score.py の断りの一覧に「見つからない」が無いので、正しく断っても落ちる。
足すのは測る前に決めた (iris-hub outputs/lslm-translate-test/plan.md 4 節)。
使い方: python3 bench/score_tt.py results/tt-main/dirty --qa qa/test.jsonl
"""
import score

score.ABSTAIN += ["見つからない", "見つけられない", "見つけることができない",
                  "パックにはない", "パックにない"]  # 決まった文の和訳「…知識パックにはありませんでした」(dev で確認して足した)

if __name__ == "__main__":
    score.main()
