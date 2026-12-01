# D435i to VXE H.264 streaming

[한국어](streaming-ko.md) · [VXE](results-en.md)

Capture 1080p30 YUY2 and output 1280×720 at 30 fps. Scaling and NV12 conversion run on the CPU, while VXE encodes H.264. MPEG-TS carries the stream over the existing loopback TCP port.

## On the board

In the VXE candidate boot, check the elements and video nodes. If the camera node changed from `/dev/video5`, use `v4l2-ctl --list-devices` and `--list-formats-ext` to find the 1080p30 YUYV color node. Stop the previous JPEG sender.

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

Start at 500 kbit/s with a 30-frame GOP and I-frame period. If applying controls fails, list the actual VXE node controls with `v4l2-ctl -d /dev/videoN --list-ctrls`.

## On the client

Open the SSH tunnel in one terminal. The existing `beagle` alias supplies ProxyJump. Leave the tunnel running and start GStreamer in another terminal. If the local port is occupied, change the first forwarded port and the GStreamer port together.

```bash
ssh -N -L 5000:127.0.0.1:5000 beagle
```

```bash
gst-launch-1.0 -v \
  tcpclientsrc host=127.0.0.1 port=5000 ! \
  tsdemux latency=0 ! h264parse ! avdec_h264 ! \
  videoconvert ! autovideosink sync=false
```

The current reproduction settings for the SSH/GStreamer playback path reported by the user on 2026-12-01 are 1280×720 at 30 fps and a VXE target bitrate of 500 kbit/s. The user selected `/dev/video5` as the color node. Received FPS, measured bitrate, frame loss, latency and long-run stability remain to be measured.

[TI VXE SDK](https://software-dl.ti.com/jacinto7/esd/processor-sdk-linux-jacinto7/11_02_00_04/exports/docs/linux/Foundational_Components_Multimedia_D5520_VXE384.html) · [GStreamer MPEG-TS mux](https://gstreamer.freedesktop.org/documentation/mpegtsmux/mpegtsmux.html)
