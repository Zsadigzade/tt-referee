import pytest

from tt_referee.score import ScoreState, timeline

L, R = "left", "right"


def test_serve_changes_after_two_points():
    states = timeline(L, [L, L])
    assert states[0] == ScoreState(1, 0, L, 0, 0)
    assert states[1] == ScoreState(2, 0, R, 0, 0)


def test_11_9_ends_game_and_resets_scores():
    s = timeline(L, [L] * 9 + [R] * 9 + [L, L])[-1]
    assert (s.left, s.right, s.games_left, s.games_right) == (0, 0, 0, 1)  # the winner now plays on the right


def test_from_10_10_serve_alternates_every_point():
    states = timeline(L, [L] * 10 + [R] * 10 + [L, R, L, R])
    # 20 points played -> 10 two-point turns, so the first server serves at 10-10
    assert states[19].server == L
    assert [s.server for s in states[20:24]] == [R, L, R, L]


def test_11_10_is_not_over_and_13_11_is():  # Review Focus 5
    states = timeline(L, [L] * 10 + [R] * 10 + [L, R, L, L])
    assert (states[20].left, states[20].right, states[20].games_left) == (11, 10, 0)
    assert (states[22].left, states[22].right, states[22].games_left) == (12, 11, 0)
    assert (states[23].left, states[23].right, states[23].games_right) == (0, 0, 1)  # 13-11, ends changed


def test_players_change_ends_so_the_same_side_opens_the_next_game():
    states = timeline(L, [R] * 11 + [L, L, R])
    assert states[10] == ScoreState(0, 0, L, 1, 0)  # the winner moved to the left, the other player opens there
    assert [s.server for s in states[11:14]] == [L, R, R]


def test_one_player_wins_two_games_from_both_ends():
    states = timeline(R, [L] * 11 + [R] * 11)
    assert states[10] == ScoreState(0, 0, R, 0, 1)
    assert states[-1] == ScoreState(0, 0, R, 2, 0)


@pytest.mark.parametrize("first,winners", [("top", [L]), (L, [L, "nobody"]), (L, [None])])
def test_bad_sides_raise(first, winners):
    with pytest.raises(ValueError):
        timeline(first, winners)
