import json

import pytest

from tt_referee import __main__, evaluate, labels, match, reel


def test_labelled_match(monkeypatch, tmp_path):
    (tmp_path / "extended").mkdir()
    (tmp_path / "extended/demo.json").write_text("{}")
    monkeypatch.setattr(labels, "net_x", lambda *_: 20)
    monkeypatch.setattr(labels, "load_video", lambda *_: [
        labels.Rally("demo", 0, 20, "left", "out", "left", ()),
        labels.Rally("demo", 21, 40, "left", "net", "right", ()),
    ])
    track = {i: (5*i, 100-5*abs(i-10), 1) for i in range(21)}
    first, second = match.build("demo", track, tmp_path)["rallies"]
    assert first["events"] == [
        dict(frame=0, kind="serve", side="left", source="label"),
        dict(frame=10, kind="bounce", side="right", source="track"),
    ]
    assert first["predicted"] == "right" and first["truth"] == "left" and not first["correct"]
    assert second["correct"] and second["score"]["right"] == 2


def test_inferred_evidence_and_unknown_point():
    track = {i: (4*i, 100-5*abs(i-center), 1) for center in (10, 40)
             for i in range(center-10, center+11)}
    first, second = match.build_rallies(track, 100, [(0, 50, "right"), (60, 70, None)])
    assert first["events"][2] == dict(frame=25, kind="hit", side="left", source="inferred")
    assert first["predicted"] == "left"
    assert second["predicted"] is None and second["score"] == first["score"]
    assert "truth" not in first


def test_video_without_labels_is_cut_automatically(tmp_path):
    # serve from the left, bounce left at 20 and right at 65, then the ball leaves
    track = {f: (400 + 12*f, 500 - 4*min(abs(f-20), abs(f-65)), 1) for f in range(91)}
    data = match.build("phone", track, tmp_path, table=(300, 300, 1580, 700))
    rally, = data["rallies"]
    assert (rally["start"], rally["server"], rally["predicted"]) == (6, "left", "left")
    assert rally["score"]["left"] == 1 and "truth" not in rally and data["message"].startswith("1 rallies")
    assert match.build("phone", track, tmp_path, table=(300, 300, 1000, 700))["rallies"] == []  # floor


def test_reel_commands(tmp_path):
    data = dict(fps=10, rallies=[dict(start=2, end=9, predicted="left"),
                                dict(start=20, end=29, predicted="right")])
    args = data, tmp_path / "a video.mp4", tmp_path / "out.mp4", tmp_path
    first, second, concat = reel.commands(*args)
    assert first[2:8] == ["-ss", "0.000000", "-i", str(args[1]), "-t", "1.500000"]
    assert second[3] == "1.500000" and second[7] == "2.000000"
    assert "concat" in concat and concat[-1] == str(args[2])
    only, _ = reel.commands(*args, side="right", pad=0)
    assert only[3] == "2.000000" and only[7] == "1.000000"
    with pytest.raises(ValueError):
        reel.commands(*args, pad=-1)


def test_missing_ffmpeg(monkeypatch):
    monkeypatch.setattr(reel.shutil, "which", lambda _: None)
    with pytest.raises(SystemExit, match="ffmpeg on PATH"):
        reel.render({}, None, None, None, 0)


def test_report_changes_ends_after_a_game():
    point = [labels.Event(0, "serve", "left"), labels.Event(10, "bounce", "left")]  # no second bounce: right wins
    rallies = match._score([(i, i, "left", point) for i in range(12)])
    assert {r["predicted"] for r in rallies} == {"right"}
    assert rallies[10]["score"] == dict(left=0, right=0, server="left", games_left=1, games_right=0)
    assert rallies[11]["score"] == dict(left=0, right=1, server="left", games_left=1, games_right=0)


SERVE = {f: (400 + 12*f, 500 - 4*min(abs(f-20), abs(f-65)), 1) for f in range(91)}  # filmed at 120 fps
BOX = (300, 300, 1580, 700)


def test_slow_motion_needs_the_capture_rate(tmp_path):
    played = match.build("phone", SERVE, tmp_path, fps=30, table=BOX)
    assert played["rallies"] == [] and "Warning: 30 frames" in played["message"]
    stated = match.build("phone", SERVE, tmp_path, fps=30, table=BOX, capture_fps=120)
    assert len(stated["rallies"]) == 1 and "Warning" not in stated["message"]
    assert stated["fps"] == 30  # the viewer and the reel seek in the file


def test_match_command_takes_the_capture_rate(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ball.json").write_text(json.dumps(SERVE))
    argv = ["tt_referee", "match", "phone", "--detections", "ball.json", "--fps", "30", "--table", "300,300,1580,700"]
    monkeypatch.setattr("sys.argv", argv + ["--capture-fps", "120"])
    __main__.main()
    assert capsys.readouterr().out.startswith("1 rallies")
    monkeypatch.setattr("sys.argv", argv)
    __main__.main()
    assert "Warning: 30 frames" in capsys.readouterr().out


def small_video(path, size=(64, 48), fps=30):
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    path.parent.mkdir(parents=True, exist_ok=True)
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    out.write(np.zeros((size[1], size[0], 3), np.uint8))
    out.release()


def test_match_reads_the_frame_rate_or_asks_for_it(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ball.json").write_text("{}")
    monkeypatch.setattr("sys.argv", ["tt_referee", "match", "phone", "--detections", "ball.json"])
    with pytest.raises(SystemExit, match="frame rate of phone is unknown.*--fps"):
        __main__.main()
    small_video(tmp_path / "data/videos/phone.mp4")
    assert match.from_file("phone", tmp_path / "ball.json")["fps"] == 30
    assert match.from_file("game_1", tmp_path / "ball.json")["fps"] == 120


@pytest.mark.parametrize("stated,used", [(None, 30), (240, 240)])
def test_evaluation_uses_the_video_or_stated_rate(monkeypatch, tmp_path, stated, used):
    small_video(tmp_path / "videos/phone.mp4")
    seen = []
    rally = labels.Rally("phone", 0, 20, "left", "out", "right", ())
    monkeypatch.setattr(evaluate, "read_track", lambda *_: {})
    monkeypatch.setattr(evaluate, "rally_events", lambda *args: seen.append(args[-1]) or [])
    monkeypatch.setattr(evaluate, "from_track", lambda *args: seen.append(args[-1]) or [])
    monkeypatch.setattr(labels, "load_video", lambda *_: [rally])
    monkeypatch.setattr(labels, "_events", lambda *_: [])
    monkeypatch.setattr(labels, "net_x", lambda *_: 960)
    monkeypatch.setattr(labels, "table_box", lambda *_: BOX)
    evaluate.end_to_end(["phone"], tmp_path, stated)
    evaluate.auto(["phone"], tmp_path, stated)
    assert seen == [used, used]


def test_label_commands_refuse_another_video_size(monkeypatch, tmp_path):
    small_video(tmp_path / "videos/phone.mp4")
    with pytest.raises(ValueError, match="1920x1080.*64x48"):
        labels.net_x("phone", tmp_path)
