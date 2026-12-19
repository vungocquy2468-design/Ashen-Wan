import pytest

from app.rag.agent.numbers import unmatched_numbers


@pytest.mark.parametrize("answer,sources,missing", [
    ("60 giây, hệ số 0,95. Cần 30 INT, 45 FP [1].", ["60 seconds, 0.95"], {"30", "45"}),
    ("Bản thường 30%, +1 thêm 35%, +2 thêm 40% [1][2]", ["30%", "+1 35%"], {"2", "40%"}),
    ("AR tăng 10% [1], thủ tăng 20% [2].", ["10%", "20%"], set()),
    ("AR tăng 10% [2], thủ tăng 20% [1].", ["10%", "20%"], {"10%", "20%"}),
    ("Tốt khi đánh boss [1]. Hấp thụ −27%.", ["27%"], {"-27%"}),
    ("1. Mua với 1.500 souls [1].\n2. Thêm 1 ô [2].", ["1,500 souls", "by one."], set()),
    ("DS3 gây 10–12% [1] [2].", ["10-12%", "test"], set()),
    ("+3 [1]. −27% [2]. Hệ số 0,125 [3].", ["+3", "-27%", "0.125"], set()),
])
def test_numbers_are_checked_against_original_marked_sources(answer, sources, missing):
    assert unmatched_numbers(answer, sources) == missing
