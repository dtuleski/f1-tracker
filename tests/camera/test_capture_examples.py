"""Example-based tests for choosing the camera layer on each system."""

import cv2
import pytest

from camera.capture import CameraError, OpenCVCamera, camera_backends, fourcc_text


def test_each_system_uses_its_own_camera_layer():
    assert camera_backends("darwin") == [cv2.CAP_AVFOUNDATION]
    assert camera_backends("win32") == [cv2.CAP_DSHOW, cv2.CAP_MSMF]
    assert camera_backends("linux") == [cv2.CAP_V4L2]


def test_an_unknown_system_lets_opencv_choose():
    assert camera_backends("freebsd14") == [cv2.CAP_ANY]


def test_video_format_shown_only_when_it_is_four_letters():
    assert fourcc_text(cv2.VideoWriter_fourcc(*"MJPG")) == "MJPG"
    assert fourcc_text(844715353.0) == "YUY2"
    assert fourcc_text(-466162819.0) == ""  # DirectShow's RGB24 format ID
    assert fourcc_text(0.0) == ""


def test_the_next_layer_is_tried_when_one_cannot_open_the_camera(monkeypatch):
    tried = []

    class FakeCapture:
        def __init__(self, index, backend):
            tried.append((index, backend))
            self.backend = backend

        def isOpened(self):
            return self.backend == 2

        def set(self, prop, value):
            return True

        def get(self, prop):
            return 0

        def release(self):
            pass

    monkeypatch.setattr(cv2, "VideoCapture", FakeCapture)
    OpenCVCamera(3, backends=[1, 2]).open()
    assert tried == [(3, 1), (3, 2)]
    tried.clear()
    with pytest.raises(CameraError, match="device 3"):
        OpenCVCamera(3, backends=[1]).open()
