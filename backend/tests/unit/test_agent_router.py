import pytest

from app.rag.agent.router import Route, escalate, route
from app.rag.search_query import MULTIPLE_TARGETS


@pytest.mark.parametrize("query,names,reason", [
    ("So sánh Claymore và Lothric Knight Sword", ["Claymore", "Lothric Knight Sword"], "multiple_entities"),
    ("Irina of Carim and Orbeck of Vinheim", ["Irina of Carim", "Orbeck of Vinheim"], "multiple_entities"),
    ("Claymore có mạnh hơn không?", ["Claymore"], "comparison"),
    ("Which is better for poise?", [], "comparison"),
    ("so sanh hai cay kiem", [], "comparison"),
    ("Ai dạy pyromancy và người đó ở khu vực nào?", [], "multi_step"),
    ("Linh hồn boss nào tạo Moonlight Greatsword và boss đó ở đâu?", ["Moonlight Greatsword"], "multi_step"),
    ("Vũ khí Heavy +10 nào mạnh nhất?", [], "ranking"),
    ("top 5 weapons by physical damage", [], "ranking"),
])
def test_complex_questions_go_to_agent(query, names, reason):
    assert route(query, names) == Route(True, reason)


@pytest.mark.parametrize("query,names", [
    ("Claymore Heavy +10 physical damage?", ["Claymore"]),
    ("Linh hồn của Oceiros dùng làm gì?", []),  # "hồn" không phải "hơn".
    ("Claymore rơi ở đâu?", ["Claymore"]),  # "rơi" không phải "rồi".
    ("Which item can I give Blacksmith Andre to increase the Estus Flask count?",
     ["Blacksmith Andre", "Estus Flask"]),  # Hai tên nhưng không có từ nối: một câu hỏi.
    ("Karla dark sorceries", ["Karla"]),
])
def test_simple_questions_stay_on_pipeline(query, names):
    assert route(query, names) == Route(False, "simple")


def test_escalate_only_when_pipeline_found_nothing_or_refused_multiple_targets():
    assert escalate({"items": [], "warnings": [MULTIPLE_TARGETS]}) == Route(True, "multiple_targets")
    assert escalate({"items": [], "warnings": []}) == Route(True, "no_evidence")
    # Biến thể không tồn tại: giữ câu trả lời rỗng có cảnh báo, không thử lại bằng agent.
    assert escalate({"items": [], "warnings": ["No exact variant found"]}) == Route(False, "pipeline_ok")
    assert escalate({"items": [{"chunk_id": "a"}], "warnings": []}) == Route(False, "pipeline_ok")
