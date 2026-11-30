"""Adversarial quality-gate pairs. The gate is a heuristic filter, not proof: it only blocks known critical errors."""

import pytest

from mac_live_translator.memory.engine import TranslationMemory
from mac_live_translator.memory.quality import check_quality

BAD = [
    # person reversal
    ("I will call you tomorrow.", "Ngày mai bạn sẽ gọi tôi.", "person order"),
    ("I think you are right.", "Bạn nghĩ tôi đúng.", "person order"),
    ("Can you help me today?", "Hôm nay tôi có thể giúp bạn không?", "person order"),
    ("I agree with this plan.", "Bạn đồng ý với kế hoạch này.", "person mismatch"),
    ("You should review the plan.", "Tôi nên xem lại kế hoạch.", "person mismatch"),
    ("We approved the budget.", "Họ đã duyệt ngân sách.", "person mismatch"),
    ("They approved the budget.", "Chúng tôi đã duyệt ngân sách.", "person mismatch"),
    ("He approved the budget.", "Cô ấy đã duyệt ngân sách.", "person mismatch"),
    ("She approved the budget.", "Anh ấy đã duyệt ngân sách.", "person mismatch"),
    # negation lost / added
    ("We do not ship the release today.", "Hôm nay chúng tôi giao bản phát hành.", "negation lost"),
    ("Nobody approved the budget.", "Mọi người đã duyệt ngân sách.", "negation lost"),
    ("We ship without the release notes.", "Chúng tôi giao cùng ghi chú phát hành.", "negation lost"),
    ("We ship the release today.", "Hôm nay chúng tôi không giao bản phát hành.", "negation added"),
    ("We ship the release today.", "Hôm nay chúng tôi chưa giao bản phát hành.", "negation added"),
    ("Please send the release notes.", "Đừng gửi ghi chú phát hành.", "negation added"),
    ("The team reviews the plan.", "Nhóm chẳng xem kế hoạch.", "negation added"),
    # numbers and quantity order
    ("We have 3 managers and 5 engineers.", "Chúng tôi có 5 quản lý và 3 kỹ sư.", "number mismatch"),
    ("We need three licenses today.", "Hôm nay chúng tôi cần bốn giấy phép.", "number mismatch"),
    ("We need two managers and five engineers.", "Chúng tôi cần năm quản lý và hai kỹ sư.", "number mismatch"),
    # modality
    ("You must send the release notes.", "Bạn có thể gửi ghi chú phát hành.", "modality lost"),
    ("You should send the release notes.", "Bạn phải gửi ghi chú phát hành.", "modality lost"),
    ("You can send the release notes.", "Bạn phải gửi ghi chú phát hành.", "modality lost"),
    ("You send the release notes.", "Bạn phải gửi ghi chú phát hành.", "modality added"),
    ("You send the release notes.", "Bạn nên gửi ghi chú phát hành.", "modality added"),
    ("You send the release notes.", "Bạn có thể gửi ghi chú phát hành.", "modality added"),
    ("You must not send the release notes.", "Bạn không phải gửi ghi chú phát hành.", "modality changed"),
    # tense
    ("We will ship the release.", "Chúng tôi giao bản phát hành.", "tense lost"),
    ("We shipped it yesterday.", "Chúng tôi giao nó.", "tense lost"),
    ("We ship the release today.", "Hôm nay chúng tôi sẽ giao bản phát hành.", "tense added"),
    ("We ship the release today.", "Hôm nay chúng tôi đã giao bản phát hành.", "tense added"),
]

GOOD = [
    ("I will call you tomorrow.", "Ngày mai tôi sẽ gọi bạn."),
    ("I think you are right.", "Tôi nghĩ bạn đúng."),
    ("Can you help me today?", "Hôm nay bạn có thể giúp tôi không?"),
    ("They approved the budget.", "Họ đã duyệt ngân sách."),
    ("She told him to wait.", "Cô ấy bảo anh ấy chờ."),
    ("We do not ship the release today.", "Hôm nay chúng tôi không giao bản phát hành."),
    ("We ship without the release notes.", "Chúng tôi giao mà không có ghi chú phát hành."),
    ("Do you ship the release today?", "Hôm nay bạn có giao bản phát hành không?"),
    ("Please do not send the release notes.", "Đừng gửi ghi chú phát hành."),
    ("The release is unavailable today.", "Bản phát hành không có sẵn hôm nay."),
    ("We have 3 managers and 5 engineers.", "Chúng tôi có 3 quản lý và 5 kỹ sư."),
    ("We need three licenses today.", "Hôm nay chúng tôi cần ba giấy phép."),
    ("We need two managers and five engineers.", "Chúng tôi cần hai quản lý và năm kỹ sư."),
    ("You must send the release notes.", "Bạn phải gửi ghi chú phát hành."),
    ("You should send the release notes.", "Bạn nên gửi ghi chú phát hành."),
    ("You can send the release notes.", "Bạn có thể gửi ghi chú phát hành."),
    ("You must not send the release notes.", "Bạn không được gửi ghi chú phát hành."),
    ("We will ship the release.", "Chúng tôi sẽ giao bản phát hành."),
    ("We shipped it yesterday.", "Hôm qua chúng tôi đã giao nó."),
    ("The meeting space is ready today.", "Không gian họp đã sẵn sàng hôm nay."),
    ("Give it a try, it is okay.", "Cứ thử đi, không sao đâu."),
]


@pytest.mark.parametrize("en,vi,why", BAD)
def test_known_bad_pair_is_rejected(en, vi, why):
    assert check_quality(en, vi) == why
    m = TranslationMemory("m")
    assert m.commit(en, vi, "", "full", 0) == why
    assert m.lookup(en) is None


@pytest.mark.parametrize("en,vi", GOOD)
def test_good_pair_is_accepted(en, vi):
    assert check_quality(en, vi) is None


def test_heuristic_limit_is_documented():
    """A fluent but wrong pair passes: the filter is not proof. This is why unverified entries are session-only."""
    assert check_quality("The release is blocked by legal.", "Bản phát hành bị chặn bởi bộ phận kế toán.") is None
