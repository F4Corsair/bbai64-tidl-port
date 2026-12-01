# D435i → VXE H.264 스트리밍

[English](streaming-en.md) · [VXE](results-ko.md)

1080p30 YUY2 입력을 1280×720·30 fps로 변환한다. 축소와 NV12 변환은 CPU가 처리하고 VXE가 H.264를 인코딩한다. MPEG-TS에 담아 기존 로컬 TCP 포트로 송신한다.

## 보드에서

VXE 후보로 부팅한 보드에서 아래 요소와 장치 노드를 확인한다. `/dev/video5`가 바뀌었다면 `v4l2-ctl --list-devices`와 해당 노드의 `--list-formats-ext`로 1080p30 YUYV 컬러 노드를 선택한다. 이전 JPEG 송신기는 종료한다.

```bash
for element in v4l2h264enc h264parse mpegtsmux tcpserversink; do
  gst-inspect-1.0 "$element" >/dev/null || break
done
```

```bash
gst-launch-1.0 -v \
  v4l2src device=/dev/video5 io-mode=mmap ! \
  'video/x-raw,format=YUY2,width=1920,height=1080,framerate=30/1' ! \
  videoscale ! videoconvert ! \
  'video/x-raw,format=NV12,width=1280,height=720,framerate=30/1' ! \
  v4l2h264enc extra-controls="controls,video_bitrate=500000,video_gop_size=30,h264_i_frame_period=30" ! \
  h264parse config-interval=-1 ! \
  'video/x-h264,stream-format=byte-stream,alignment=au' ! \
  mpegtsmux alignment=7 ! tcpserversink host=127.0.0.1 port=5000
```

초기 비트레이트는 500 kbit/s, GOP와 I-frame 주기는 30프레임이다. 인코더 제어 적용 오류가 있으면 실제 VXE 노드에서 `v4l2-ctl -d /dev/videoN --list-ctrls`로 이름을 확인한다.

## 클라이언트에서

별도 터미널에서 SSH 터널을 연다. `beagle`에 설정된 ProxyJump를 그대로 사용한다. 터널을 열어 둔 채 다른 터미널에서 GStreamer를 실행한다. 로컬 포트가 사용 중이면 터널의 첫 포트와 GStreamer 포트를 함께 바꾼다.

```bash
ssh -N -L 5000:127.0.0.1:5000 beagle
```

```bash
gst-launch-1.0 -v \
  tcpclientsrc host=127.0.0.1 port=5000 ! \
  tsdemux latency=0 ! h264parse ! avdec_h264 ! \
  videoconvert ! autovideosink sync=false
```

2026-12-01 사용자가 보고한 SSH/GStreamer 재생 경로의 현재 재현 설정은 1280×720·30 fps, VXE 목표 비트레이트 500 kbit/s다. `/dev/video5`는 사용자가 지정한 컬러 노드다. 수신 FPS, 실측 비트레이트, 프레임 손실, 지연과 장시간 안정성은 후속 측정 대상이다.

[TI VXE SDK](https://software-dl.ti.com/jacinto7/esd/processor-sdk-linux-jacinto7/11_02_00_04/exports/docs/linux/Foundational_Components_Multimedia_D5520_VXE384.html) · [GStreamer MPEG-TS mux](https://gstreamer.freedesktop.org/documentation/mpegtsmux/mpegtsmux.html)
