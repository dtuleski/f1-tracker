"""Example-based tests for the AprilTag / color setting and learned colors in the app (CC-01, CC-02, CC-08 to CC-16)."""

import sys
import time
from pathlib import Path

import cv2
import pytest
from app_helpers import NOR, PIA, make_service
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parents[1] / "camera"))
from color_helpers import carpet, lamp, mclaren, red_bull  # noqa: E402

from camera.camera_source import CameraSource  # noqa: E402
from camera.capture import ScriptedFrames  # noqa: E402
from race_engine import Car  # noqa: E402
from app.server import create_app  # noqa: E402
from app.video_test_service import VideoTestService  # noqa: E402

VER = Car("", 1, "Max Verstappen", "VER", "Red Bull", "#3671C6", 3)


class Scene:
    """What the scripted camera shows; tests swap the frame."""

    def __init__(self):
        self.frame = carpet()

    def frames(self):
        while True:
            yield self.frame

    def source(self, device):
        return ScriptedFrames(self.frames(), on_read=lambda i: time.sleep(0.003))


@pytest.fixture
def client(tmp_path):
    service, clock, store, results, cars = make_service(tmp_path, cars=(NOR, PIA, VER))
    scene = Scene()
    cam = CameraSource(
        clock,
        settings=store.get_camera_settings,
        make_frame_source=scene.source,
        color_cars=lambda: [(c.tag_id, p) for c in store.list_cars() if (p := store.get_color_profiles().get(c.id))],
        empty_track=store.get_empty_track,
    )
    service.sources["camera"] = cam
    video = VideoTestService(tmp_path / "data" / "video-test")
    with TestClient(create_app(service, store, results, video)) as c:
        c.cars = {car.driver_code: car for car in cars}
        c.tmp, c.scene, c.store, c.clock = tmp_path, scene, store, clock
        yield c


def put_settings(client, **changes):
    body = {"line_start": [0.08, 0.5], "line_end": [0.92, 0.5], "direction": 1, "roi_margin_px": 400, "tag_size_mm": 25}
    body.update(changes)
    return client.put("/api/camera/settings", json=body)


def open_camera(client):
    client.post("/api/camera/open", json={"device_index": 2})
    end = time.monotonic() + 3
    while client.get("/api/camera/status").json()["state"] != "running" and time.monotonic() < end:
        time.sleep(0.02)


CAR_BOX = [590 / 1280, 260 / 720, 690 / 1280, 460 / 720]  # around a car at (640, 360)


def show(client, frame):
    client.scene.frame = frame
    time.sleep(0.1)  # let the camera thread read the new scene


def take_empty_track(client, frame=None):
    show(client, carpet() if frame is None else frame)
    return client.post("/api/camera/empty-track")


def learn(client, code, frame, box=CAR_BOX):
    show(client, frame)
    return client.post(f"/api/camera/colors/{client.cars[code].id}", json={"box": box})


def colors(client):
    return {c["code"]: c for c in client.get("/api/camera/colors").json()["cars"]}


def test_mode_is_saved_and_the_camera_choice_is_kept(client):
    client.post("/api/camera/open", json={"device_index": 2})
    assert client.get("/api/camera/settings").json()["id_mode"] == "tag"
    r = put_settings(client, id_mode="color")
    assert r.status_code == 200 and r.json()["id_mode"] == "color" and r.json()["device_index"] == 2
    assert client.get("/api/camera/status").json()["id_mode"] == "color"
    assert put_settings(client).json()["id_mode"] == "color"  # saving the line keeps the mode
    assert put_settings(client, id_mode="tag").json()["id_mode"] == "tag"


def test_teaching_colors(client):
    assert not any(c["learned"] for c in colors(client).values())
    assert client.get("/api/camera/colors").json()["empty_track"] is None
    r = client.post("/api/camera/empty-track")
    assert r.status_code == 400 and "Open the camera" in r.json()["error"]
    put_settings(client, id_mode="color")
    open_camera(client)
    r = learn(client, "NOR", mclaren(carpet(), (640, 360)))
    assert r.status_code == 400 and "Take the empty track first" in r.json()["error"]
    r = take_empty_track(client)
    assert r.status_code == 200 and r.json()["empty_track"]
    assert client.store.empty_track_file.exists()
    assert learn(client, "NOR", carpet()).status_code == 400  # nothing in the box
    assert learn(client, "NOR", mclaren(carpet(), (640, 360)), box=[0.5, 0.5, 0.501, 0.501]).status_code == 400  # too small
    assert learn(client, "NOR", mclaren(carpet(), (640, 360))).status_code == 200
    assert learn(client, "VER", red_bull(carpet(), (640, 360))).status_code == 200
    c = learn(client, "PIA", mclaren(carpet(), (640, 360))).json()["cars"]
    by_code = {x["code"]: x for x in c}
    assert by_code["NOR"]["learned"] and by_code["VER"]["learned"] and by_code["PIA"]["learned"]
    assert by_code["PIA"]["looks_like"] == ["NOR"] and by_code["VER"]["looks_like"] == []
    # Deleting a car forgets its colors.
    client.delete(f"/api/cars/{client.cars['PIA'].id}")
    assert "PIA" not in colors(client)
    assert client.cars["PIA"].id not in client.store.get_color_profiles()


def start_camera_qualifying(client, codes):
    ids = [client.cars[c].id for c in codes]
    return client.post("/api/qualifying", json={"car_ids": ids, "minutes": 1, "min_lap_time_s": 1})


def test_color_session_needs_taught_cars_that_look_different(client):
    put_settings(client, id_mode="color")
    open_camera(client)
    take_empty_track(client)
    assert client.post("/api/source", json={"kind": "camera"}).status_code == 200
    r = start_camera_qualifying(client, ["NOR", "VER"])
    assert r.status_code == 400 and "Teach NOR's colors" in r.json()["error"]
    learn(client, "NOR", mclaren(carpet(), (640, 360)))
    learn(client, "PIA", mclaren(carpet(), (640, 360)))
    learn(client, "VER", red_bull(carpet(), (640, 360)))
    r = start_camera_qualifying(client, ["NOR", "PIA"])
    assert r.status_code == 400 and "look alike" in r.json()["error"]
    assert start_camera_qualifying(client, ["NOR", "VER"]).status_code == 200


def test_color_laps_reach_the_session(client):
    put_settings(client, id_mode="color", direction=-1)  # cars drive up the image
    open_camera(client)
    take_empty_track(client, lamp(carpet(), (640, 360)))  # a warm lamp lights the line
    learn(client, "NOR", mclaren(carpet(), (640, 360)))
    learn(client, "VER", red_bull(carpet(), (640, 360)))
    client.scene.frame = carpet()
    client.post("/api/source", json={"kind": "camera"})
    start_camera_qualifying(client, ["NOR", "VER"])
    client.post("/api/session/start")
    client.scene.frame = lamp(carpet(), (640, 360))  # the lit carpet alone is no car (unit test checks this)
    time.sleep(0.2)
    for y in range(650, 60, -30):  # VER drives up across the line, through the light
        client.scene.frame = lamp(red_bull(carpet(), (640, y)), (640, 360))
        client.clock.advance(0.04)
        time.sleep(0.02)
    client.scene.frame = lamp(carpet(), (640, 360))
    end = time.monotonic() + 2
    while time.monotonic() < end:
        client.clock.advance(0.05)  # camera frames are timed by the session clock
        status = client.get("/api/camera/status").json()
        if "3" in status["last_pass_frames"]:
            break
        time.sleep(0.02)
    assert status["last_pass_frames"].get("3", 0) > 0 and "1" not in status["last_pass_frames"]


def test_tag_mode_and_simulation_dont_need_colors(client):
    put_settings(client, id_mode="color")  # simulation is the source: colors don't matter
    assert start_camera_qualifying(client, ["NOR", "PIA"]).status_code == 200
    client.post("/api/session/start")
    client.post("/api/session/end")
    client.post("/api/session/close")
    put_settings(client, id_mode="tag")
    open_camera(client)
    client.post("/api/source", json={"kind": "camera"})
    assert start_camera_qualifying(client, ["NOR", "PIA"]).status_code == 200


def test_mode_and_colors_cant_change_during_a_session(client):
    start_camera_qualifying(client, ["NOR", "VER"])
    r = put_settings(client, id_mode="color")
    assert r.status_code == 400 and "between sessions" in r.json()["error"]
    assert put_settings(client, line_start=[0.2, 0.5]).status_code == 200  # other changes still allowed
    r = client.post(f"/api/camera/colors/{client.cars['NOR'].id}", json={"box": CAR_BOX})
    assert r.status_code == 400 and "between sessions" in r.json()["error"]
    r = client.post("/api/camera/empty-track")
    assert r.status_code == 400 and "between sessions" in r.json()["error"]


def color_video(tmp_path, fps=240, count=120):
    """The Red Bull driving up through the middle of a 640x360 clip."""
    path = tmp_path / "color.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (640, 360))
    for k in range(count):
        writer.write(cv2.resize(red_bull(carpet(), (640, 650 - 1500 * k / fps)), (640, 360)))
    writer.release()
    return path.read_bytes()


def wait_video(client):
    end = time.monotonic() + 20
    while (s := client.get("/api/video-test/status").json())["state"] == "running" and time.monotonic() < end:
        time.sleep(0.05)
    return s


def test_video_test_uses_the_learned_colors(client):
    put_settings(client, id_mode="color")
    client.post("/api/video-test/upload?name=IMG_0002.MOV", content=color_video(client.tmp), headers={"Content-Type": "application/octet-stream"})
    run = {"line_start": [0.1, 0.5], "line_end": [0.9, 0.5], "direction": -1, "tag_size_mm": 25}
    r = client.post("/api/video-test/run", json=run)
    assert r.status_code == 400 and "learned cars" in r.json()["error"]
    open_camera(client)
    take_empty_track(client)
    learn(client, "NOR", mclaren(carpet(), (640, 360)))
    learn(client, "VER", red_bull(carpet(), (640, 360)))
    r = client.post("/api/video-test/run", json=run)
    assert r.status_code == 200 and r.json()["id_mode"] == "color"
    s = wait_video(client)
    assert s["state"] == "done", s
    assert [x["tag_id"] for x in s["report"]["passes"] if x["counted"]] == [3]  # VER, found by color
    client.post("/api/video-test/run", json={**run, "id_mode": "tag"})
    assert wait_video(client)["report"]["passes"] == []  # no tag on this car


# ----- light gate mode (LG-01, LG-02, LG-11) ------------------------------------------

from camera.light_gate import CarLook  # noqa: E402

WHOLE_CAR = [580 / 1280, 250 / 720, 700 / 1280, 470 / 720]


def test_gate_mode_learns_whole_cars_separately(client):
    put_settings(client, id_mode="gate")
    open_camera(client)
    take_empty_track(client)
    assert colors(client)["NOR"]["learned"] is False
    assert learn(client, "NOR", mclaren(carpet(), (640, 360)), box=WHOLE_CAR).status_code == 200
    assert learn(client, "VER", red_bull(carpet(), (640, 360)), box=WHOLE_CAR).status_code == 200
    assert isinstance(client.store.get_car_looks()[client.cars["NOR"].id], CarLook)
    assert client.store.get_color_profiles() == {}  # colour mode keeps its own learned cars
    assert client.get("/api/camera/colors").json()["mode"] == "gate"
    put_settings(client, id_mode="color")
    assert colors(client)["NOR"]["learned"] is False


def test_gate_session_needs_taught_cars(client):
    put_settings(client, id_mode="gate")
    open_camera(client)
    take_empty_track(client)
    client.post("/api/source", json={"kind": "camera"})
    r = start_camera_qualifying(client, ["NOR", "VER"])
    assert r.status_code == 400 and "Teach NOR for the light gate" in r.json()["error"]
    learn(client, "NOR", mclaren(carpet(), (640, 360)), box=WHOLE_CAR)
    learn(client, "PIA", mclaren(carpet(), (640, 360)), box=WHOLE_CAR)
    learn(client, "VER", red_bull(carpet(), (640, 360)), box=WHOLE_CAR)
    r = start_camera_qualifying(client, ["NOR", "PIA"])
    assert r.status_code == 400 and "look alike" in r.json()["error"]
    assert start_camera_qualifying(client, ["NOR", "VER"]).status_code == 200
