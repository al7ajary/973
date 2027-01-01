import hashlib, sys, os, json, time, random, uuid, mimetypes, struct, math, argparse
import urllib.request, urllib.error, urllib.parse

BASE = "http://100.92.182.49:8188"
HOME = os.path.expanduser("~")
OUT_IMG = os.path.join(HOME, "Pictures", "ComfyUI-Hermes")
OUT_VID = os.path.join(HOME, "Videos", "ComfyUI-Hermes")
VID_EXT = (".mp4", ".webm", ".mkv", ".mov", ".gif")
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
NEG_VIDEO = "blurry, low quality, worst quality, distorted, deformed, jpeg artifacts, extra fingers, subtitles, watermark, text, cluttered background"


def http(method, url, data=None, headers=None, timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit("HTTP %s from %s: %s" % (e.code, url, e.read().decode(errors="replace")[:1500]))
    except Exception as e:
        sys.exit("Connection error to %s: %r" % (url, e))


def quiet(fn):
    try:
        fn()
    except BaseException:
        pass


def free_comfy():
    http("POST", BASE + "/free", json.dumps({"unload_models": True, "free_memory": True}).encode(),
         {"Content-Type": "application/json"}, timeout=30)


def upload(path):
    name = "hermes_" + uuid.uuid4().hex[:8] + os.path.splitext(path)[1].lower()
    boundary = "----hermes" + uuid.uuid4().hex
    with open(path, "rb") as f:
        content = f.read()
    ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
    body = ("--%s\r\nContent-Disposition: form-data; name=\"image\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
            % (boundary, name, ctype)).encode() + content + b"\r\n"
    body += ("--%s\r\nContent-Disposition: form-data; name=\"type\"\r\n\r\ninput\r\n--%s\r\n"
             "Content-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--%s--\r\n"
             % (boundary, boundary, boundary)).encode()
    res = json.loads(http("POST", BASE + "/upload/image", body,
                          {"Content-Type": "multipart/form-data; boundary=" + boundary}, timeout=120))
    sub = res.get("subfolder", "")
    return (sub + "/" if sub else "") + res["name"]


def img_size(path):
    with open(path, "rb") as f:
        d = f.read()
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", d[16:24])
    if d[:2] == b"\xff\xd8":
        i = 2
        while i < len(d) - 9:
            if d[i] != 0xFF:
                i += 1
                continue
            m = d[i + 1]
            if m == 0xFF:
                i += 1
                continue
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", d[i + 5:i + 9])
                return w, h
            if m == 0xD8 or m == 0x01 or 0xD0 <= m <= 0xD7:
                i += 2
                continue
            i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    return None


def rnd(v, m):
    return max(m, int(round(v / float(m))) * m)


def from_ratio(r, area, m):
    w = math.sqrt(area * r)
    return rnd(w, m), rnd(w / r, m)


def parse_size(size, area, m, lo, hi):
    """WxH or ratio like 16:9 -> (w, h) rounded to multiple of m, or None."""
    if not size:
        return None
    s = size.lower().replace("\u00d7", "x").replace(" ", "")
    w = h = None
    if "x" in s:
        a, b = s.split("x", 1)
        w, h = rnd(float(a), m), rnd(float(b), m)
    elif ":" in s:
        a, b = s.split(":", 1)
        w, h = from_ratio(float(a) / float(b), area, m)
    if w is None:
        return None
    return max(lo, min(hi, w)), max(lo, min(hi, h))


def pick_size(size, ref, area, m, default, lo, hi):
    r = parse_size(size, area, m, lo, hi)
    if r:
        return r
    if ref:
        d = img_size(ref)
        if d:
            w, h = from_ratio(d[0] / float(d[1]), area, m)
            return max(lo, min(hi, w)), max(lo, min(hi, h))
    return default


def wf_image(prompt, w, h, count, seed, steps):
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b.safetensors", "type": "lumina2", "device": "default"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["3", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["3", 0]}},
        "6": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": count}},
        "7": {"class_type": "KSampler", "inputs": {"model": ["2", 0], "positive": ["4", 0], "negative": ["5", 0],
              "latent_image": ["6", 0], "seed": seed, "steps": steps, "cfg": 1.0, "sampler_name": "res_multistep",
              "scheduler": "simple", "denoise": 1.0}},
        "8": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["8", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "hermes"}},
    }


def wf_edit(prompt, refs, w, h, seed, steps, custom):
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_int8_convrot.safetensors", "type": "qwen_image", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "5": {"class_type": "QwenImage21Cache", "inputs": {"device": "auto", "dtype": "default", "model": ["1", 0]}},
    }
    enc = {"prompt": prompt, "negative_prompt": "", "resolution": 0, "clip": ["2", 0], "vae": ["3", 0]}
    for i, r in enumerate(refs[:10]):
        lid = str(20 + i)
        wf[lid] = {"class_type": "LoadImage", "inputs": {"image": r}}
        enc["images.image_%d" % (i + 1)] = [lid, 0]
    wf["6"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc}
    wf["7"] = {"class_type": "ComfySwitchNode", "inputs": {"switch": bool(custom), "on_false": ["6", 2], "on_true": ["4", 0]}}
    wf["8"] = {"class_type": "KSampler", "inputs": {"model": ["5", 0], "positive": ["6", 0], "negative": ["6", 1],
               "latent_image": ["7", 0], "seed": seed, "steps": steps, "cfg": 1, "sampler_name": "euler",
               "scheduler": "simple", "denoise": 1}}
    wf["9"] = {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}}
    wf["10"] = {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "hermes_edit"}}
    return wf


def wf_video(prompt, w, h, length, seed, steps, start):
    lat = {"vae": ["6", 0], "width": w, "height": h, "length": length, "batch_size": 1}
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["3", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG_VIDEO, "clip": ["3", 0]}},
        "6": {"class_type": "VAELoader", "inputs": {"vae_name": "wan2.2_vae.safetensors"}},
    }
    if start:
        wf["7"] = {"class_type": "LoadImage", "inputs": {"image": start}}
        lat["start_image"] = ["7", 0]
    wf["8"] = {"class_type": "Wan22ImageToVideoLatent", "inputs": lat}
    wf["9"] = {"class_type": "KSampler", "inputs": {"model": ["2", 0], "positive": ["4", 0], "negative": ["5", 0],
               "latent_image": ["8", 0], "seed": seed, "steps": steps, "cfg": 5.0, "sampler_name": "uni_pc",
               "scheduler": "simple", "denoise": 1.0}}
    wf["10"] = {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["6", 0]}}
    wf["11"] = {"class_type": "CreateVideo", "inputs": {"images": ["10", 0], "fps": 24}}
    wf["12"] = {"class_type": "SaveVideo", "inputs": {"video": ["11", 0], "filename_prefix": "video/hermes", "format": "auto", "codec": "auto"}}
    add_face_lock(wf, start)
    return wf


W14_HI = "Wan2.2-I2V-A14B-HighNoise-Q5_K_M.gguf"
W14_LO = "Wan2.2-I2V-A14B-LowNoise-Q5_K_M.gguf"
L14_HI = "wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"
L14_LO = "wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors"
VAE14 = "Wan2.1_VAE.safetensors"


def have14():
    """True when the office PC has the GGUF node, both experts, both speed LoRAs and the 2.1 VAE."""
    try:
        def opts(node, field):
            d = json.loads(http("GET", BASE + "/object_info/" + node, timeout=20))
            return d[node]["input"]["required"][field][0]
        return (W14_HI in opts("UnetLoaderGGUF", "unet_name") and W14_LO in opts("UnetLoaderGGUF", "unet_name")
                and L14_HI in opts("LoraLoaderModelOnly", "lora_name") and L14_LO in opts("LoraLoaderModelOnly", "lora_name")
                and VAE14 in opts("VAELoader", "vae_name"))
    except Exception:
        return False


def reactor_swap(images, source):
    """Face lock: swap the face in every frame with the face from the source image (ComfyUI-ReActor).
    Returns the new IMAGE ref, or None when the node is not installed."""
    try:
        d = json.loads(http("GET", BASE + "/object_info/ReActorFaceSwap", timeout=20))["ReActorFaceSwap"]["input"]
    except Exception:
        return None
    want = {"enabled": True, "swap_model": "inswapper_128.onnx", "facedetection": "retinaface_resnet50",
            "face_restore_model": "GFPGANv1.4.pth", "face_restore_visibility": 1.0, "codeformer_weight": 0.5,
            "detect_gender_input": "no", "detect_gender_source": "no", "input_faces_index": "0",
            "source_faces_index": "0", "console_log_level": 1}
    inp = {}
    for name, spec in d.get("required", {}).items():
        if name in ("input_image", "image"):
            inp[name] = images
        elif name in want:
            v = want[name]
            if isinstance(spec[0], list) and v not in spec[0]:
                v = spec[0][0]
            inp[name] = v
        elif isinstance(spec[0], list):
            inp[name] = spec[0][0]
        else:
            inp[name] = (spec[1] or {}).get("default") if len(spec) > 1 else None
    for name in d.get("optional", {}):
        if name == "source_image":
            inp[name] = source
    return inp


def add_face_lock(wf, start):
    """Insert ReActor between VAEDecode (10) and CreateVideo (11) when a start photo exists and the node is installed."""
    if not start or os.environ.get("COMFY_FACELOCK", "1") == "0":
        return
    src = ["7", 0]
    face = os.environ.get("COMFY_FACE") or os.path.join(HOME, "hermes-tools", "face.jpg")
    if os.path.isfile(face):
        wf["7f"] = {"class_type": "LoadImage", "inputs": {"image": upload(face)}}
        src = ["7f", 0]
        print("FACE SOURCE: %s" % face)
    inp = reactor_swap(["10", 0], src)
    if not inp:
        print("NOTE: face lock not installed on the office PC (ReActor); identity may drift.")
        return
    wf["10b"] = {"class_type": "ReActorFaceSwap", "inputs": inp}
    wf["11"]["inputs"]["images"] = ["10b", 0]
    print("FACE LOCK: on (ReActor)")


def wf_video14(prompt, w, h, length, seed, steps, start, txt2img=None):
    """Wan 2.2 14B image-to-video, two experts (high then low noise), 4-step speed LoRA.
    With no start image, a still is made first by z-image turbo in the same job (text-to-video)."""
    wf = {}
    if not start:
        zw, zh = txt2img or (w, h)
        wf.update({
            "z1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"}},
            "z2": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["z1", 0], "shift": 3.0}},
            "z3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b.safetensors", "type": "lumina2", "device": "default"}},
            "z4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["z3", 0]}},
            "z5": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["z3", 0]}},
            "z6": {"class_type": "EmptySD3LatentImage", "inputs": {"width": zw, "height": zh, "batch_size": 1}},
            "z7": {"class_type": "KSampler", "inputs": {"model": ["z2", 0], "positive": ["z4", 0], "negative": ["z5", 0],
                   "latent_image": ["z6", 0], "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep",
                   "scheduler": "simple", "denoise": 1.0}},
            "z8": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
            "z9": {"class_type": "VAEDecode", "inputs": {"samples": ["z7", 0], "vae": ["z8", 0]}},
        })
        img = ["z9", 0]
    else:
        wf["7"] = {"class_type": "LoadImage", "inputs": {"image": start}}
        img = ["7", 0]
    wf.update({
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": W14_HI}},
        "2": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": W14_LO}},
        "1b": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": L14_HI, "strength_model": 1.0}},
        "2b": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": L14_LO, "strength_model": 1.0}},
        "1c": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1b", 0], "shift": 5.0}},
        "2c": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2b", 0], "shift": 5.0}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["3", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG_VIDEO, "clip": ["3", 0]}},
        "6": {"class_type": "VAELoader", "inputs": {"vae_name": VAE14}},
        "8": {"class_type": "WanImageToVideo", "inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["6", 0],
              "width": w, "height": h, "length": length, "batch_size": 1, "start_image": img}},
        "9": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["1c", 0], "add_noise": "enable", "noise_seed": seed,
              "steps": steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
              "positive": ["8", 0], "negative": ["8", 1], "latent_image": ["8", 2],
              "start_at_step": 0, "end_at_step": steps // 2, "return_with_leftover_noise": "enable"}},
        "9b": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["2c", 0], "add_noise": "disable", "noise_seed": seed,
               "steps": steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple",
               "positive": ["8", 0], "negative": ["8", 1], "latent_image": ["9", 0],
               "start_at_step": steps // 2, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["9b", 0], "vae": ["6", 0]}},
        "11": {"class_type": "CreateVideo", "inputs": {"images": ["10", 0], "fps": 16}},
        "12": {"class_type": "SaveVideo", "inputs": {"video": ["11", 0], "filename_prefix": "video/hermes", "format": "auto", "codec": "auto"}},
    })
    add_face_lock(wf, start)
    return wf


def submit(wf):
    body = json.dumps({"prompt": wf}).encode()
    res = json.loads(http("POST", BASE + "/prompt", body, {"Content-Type": "application/json"}))
    return res["prompt_id"]


def collect(item):
    files = []
    for out in item.get("outputs", {}).values():
        for v in out.values():
            if isinstance(v, list):
                for x in v:
                    if isinstance(x, dict) and x.get("type", "output") == "output":
                        if str(x.get("filename", "")).lower().endswith(VID_EXT + IMG_EXT):
                            files.append(x)
    return files


def save(files):
    got_video = False
    media = []
    for x in files:
        fn = x["filename"]
        is_vid = fn.lower().endswith(VID_EXT)
        got_video = got_video or is_vid
        outdir = OUT_VID if is_vid else OUT_IMG
        os.makedirs(outdir, exist_ok=True)
        q = urllib.parse.urlencode({"filename": fn, "subfolder": x.get("subfolder", ""), "type": x.get("type", "output")})
        data = http("GET", BASE + "/view?" + q, timeout=300)
        path = os.path.join(outdir, os.path.basename(fn))
        with open(path, "wb") as f:
            f.write(data)
        print("SAVED file:", os.path.basename(path))
        media.append("MEDIA:" + path.replace("\\", "/"))
        if os.environ.get("COMFY_OPEN") == "1":
            quiet(lambda: os.startfile(path))
    print("SHOW: your whole reply must be exactly the line(s) below, copied character for character INCLUDING the word MEDIA: at the start. "
          "No bold, no backticks, no other words. Do not use vision_analyze. Never create an HTML file.")
    for m in media:
        print(m)
    if got_video:
        quiet(free_comfy)


def wait(pid, secs):
    end = time.time() + secs
    while True:
        hist = json.loads(http("GET", BASE + "/history/" + pid))
        item = hist.get(pid)
        if item:
            st = item.get("status", {})
            if st.get("status_str") == "error":
                sys.exit("ComfyUI error: " + json.dumps(st.get("messages", []))[:2000])
            files = collect(item)
            if files:
                save(files)
                return
            if st.get("completed"):
                sys.exit("Finished but no output file: " + json.dumps(item.get("outputs"))[:1000])
        if time.time() >= end:
            print("RUNNING: not finished yet. Run: python comfy.py result " + pid)
            return
        time.sleep(3)


def need_files(paths):
    for p in paths:
        if p and not os.path.isfile(p):
            sys.exit("File not found: " + str(p))


def run_edit(a, refs):
    need_files(refs)
    prompt, enhanced = build_prompt(a, "edit", len(refs))
    if not enhanced and len(refs) > 1 and "RAW:" not in (a.prompt or "").upper():
        prompt = AUTO_PRE % len(refs) + prompt
    custom = parse_size(a.size, 1024 * 1024, 32, 256, 2048)
    w, h = custom if custom else (1024, 1024)
    seed = a.seed if a.seed is not None else random.randint(0, 2 ** 31)
    ups = [upload(r) for r in refs]
    pid = submit(wf_edit(prompt, ups, w, h, seed, a.steps, bool(custom)))
    print("JOB:", pid)
    print("KIND: edit  REFS: %d  SIZE: %s  SEED: %d" % (len(refs), ("%dx%d" % (w, h)) if custom else "same as image1", seed))
    wait(pid, a.wait)


def cmd_image(a):
    if a.ref:
        if a.steps == 8:
            a.steps = 25
        run_edit(a, [a.ref])
        return
    auto = fresh_attachments()
    if auto:
        print("AUTO-ATTACH: using %d chat attachment(s), in this order:" % len(auto))
        for i, f in enumerate(auto):
            print("  <image%d> = %s" % (i + 1, os.path.basename(f)))
        if a.steps == 8:
            a.steps = 25
        run_edit(a, auto)
        return
    prompt, _ = build_prompt(a, "image")
    w, h = pick_size(a.size, None, 1024 * 1024, 16, (1024, 1024), 256, 2048)
    count = max(1, min(a.count, 4))
    seed = a.seed if a.seed is not None else random.randint(0, 2 ** 31)
    pid = submit(wf_image(prompt, w, h, count, seed, a.steps))
    print("JOB:", pid)
    print("KIND: image  SIZE: %dx%d  COUNT: %d  SEED: %d" % (w, h, count, seed))
    wait(pid, a.wait)


def cmd_edit(a):
    run_edit(a, a.ref)


def cmd_video(a):
    if not a.image:
        auto = fresh_attachments()
        if auto:
            a.image = auto[0]
            print("AUTO-ATTACH: start image = %s" % os.path.basename(a.image))
    need_files([a.image])
    big = have14() and not getattr(a, "small", False)
    seed = a.seed if a.seed is not None else random.randint(0, 2 ** 31)
    prompt, _ = build_prompt(a, "video")
    start = upload(a.image) if a.image else None
    sec = max(1.0, min(a.seconds, 5.0))
    if big:
        w, h = pick_size(a.size, a.image, 576 * 1024, 16, (576, 1024), 256, 1280)
        length = int(sec * 16) + 1
        steps = int(os.environ.get("COMFY_STEPS14", "4"))  # the speed LoRA is built for 4; ignore callers' old step counts
        steps = max(4, steps + (steps % 2))
        wf = wf_video14(prompt, w, h, length, seed, steps, start)
        label = "Wan2.2-14B " + ("image-to-video" if start else "text-to-video (still first, then animated)")
    else:
        w, h = pick_size(a.size, a.image, 960 * 544, 32, (960, 544), 256, 1280)
        length = (int(sec * 24) // 4) * 4 + 1
        wf = wf_video(prompt, w, h, length, seed, getattr(a, "steps", 0) or 24, start)
        label = "Wan2.2-5B " + ("image-to-video" if start else "text-to-video")
    pid = submit(wf)
    print("JOB:", pid)
    print("KIND: %s  SIZE: %dx%d  FRAMES: %d  SEED: %d" % (label, w, h, length, seed))
    wait(pid, a.wait)


def cmd_result(a):
    wait(a.job, a.wait)


def attach_dirs():
    roam = os.environ.get("APPDATA", os.path.join(HOME, "AppData", "Roaming"))
    loc = os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local"))
    return [os.path.join(roam, "Hermes", "composer-images"),
            os.path.join(loc, "hermes", "cache", "documents"),
            os.path.join(loc, "hermes", "cache", "images"),
            os.path.join(loc, "hermes", "image_cache")]


def all_attachments():
    fs = []
    for d in attach_dirs():
        if os.path.isdir(d):
            for root, _dirs, files in os.walk(d):
                for f in files:
                    p = os.path.join(root, f)
                    if f.lower().endswith(IMG_EXT):
                        fs.append(p)
    return fs


def fresh_attachments(max_age_min=4, gap_sec=20):
    fs = all_attachments()
    if not fs:
        return []
    newest = max(os.path.getmtime(f) for f in fs)
    if time.time() - newest > max_age_min * 60:
        return []
    grp = [f for f in fs if os.path.getmtime(f) >= newest - gap_sec]
    grp.sort(key=lambda f: (os.path.getmtime(f), f))
    # Hermes keeps several copies of each attachment in different folders. Use ONE folder only.
    order = ["cache\\images", "composer-images", "documents\\files", "native-inputs"]

    def prio(f):
        p = f.replace("/", "\\").lower()
        for k, name in enumerate(order):
            if name in p:
                return k
        return len(order)

    best = min(prio(f) for f in grp)
    grp = [f for f in grp if prio(f) == best]
    seen, out = set(), []
    for f in grp:
        try:
            with open(f, "rb") as fh:
                key = hashlib.sha1(fh.read()).hexdigest()
        except OSError:
            continue
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out[:10]


AUTO_PRE = ("Reference images <image1> to <image%d> are attached. Use them as the source of identity: the face, hair, beard, "
            "body, car model, color and place that appear in them. Follow the request below exactly. Change style, clothing, pose, "
            "background, colors or lighting only when the request says so. Request: ")


OLLAMA_PE = os.environ.get("HERMES_PE_URL", "http://127.0.0.1:11436")
PE_MODEL = os.environ.get("HERMES_PE_MODEL", "qwen3.5:9b-q4_K_M")

PE_COMMON = ("The user's request may be in Arabic (Gulf or Bahraini dialect), English, or mixed. Output ONLY the final English prompt as one "
             "paragraph: no quotes, no preface, no labels, no markdown. Apply exactly what the user asked, strongly and visibly. Do not add "
             "objects, people, text or logos the user did not ask for. Translate colors, materials and styles precisely. Where the user was "
             "vague, add concrete visual direction: lighting, camera angle, lens, composition, mood. Premium, cinematic, realistic look, "
             "no cheap AI glow. Never mention resolution, aspect ratio or size. Maximum 110 words. ")

PE_SYS = {
    "edit": ("You write prompts for Qwen Image 2.1, a multi-reference image editing model. Reference images are tagged <image1> to <image%d>. "
             "<image1> is the base canvas. Refer to the images only by these tags and state what is taken from each. Preserve the identity of "
             "every person or character (face, hair, beard, skin tone, body proportions) and the exact design of any car or product from the "
             "references, unless the user asks to change it. If the user asks for a cartoon or other style, describe that style concretely "
             "(line weight, palette, proportions) while keeping the likeness. ") + PE_COMMON,
    "image": ("You write prompts for Z-Image Turbo, a text-to-image model. Describe subject, setting, style, light and composition in plain "
              "descriptive English. ") + PE_COMMON,
    "video": ("You write prompts for Wan 2.2, a video model. Describe the subject, the motion in time order, the camera movement, light and "
              "style in one flowing paragraph. If a start image is provided, describe only the motion and keep the subject unchanged. ")
             + PE_COMMON,
}


def enhance(kind, text, n_refs=0):
    """Turn the user's words into a master prompt using the local Ollama model. Returns None on any failure."""
    sys_p = PE_SYS[kind] % n_refs if kind == "edit" else PE_SYS[kind]
    body = json.dumps({"model": PE_MODEL, "stream": False, "think": False, "keep_alive": "30m",
                       "options": {"temperature": 0.4, "num_predict": 400},
                       "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": text}]}).encode()
    try:
        req = urllib.request.Request(OLLAMA_PE + "/api/chat", data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=90) as r:
            out = json.loads(r.read())["message"]["content"].strip()
    except BaseException as e:
        print("ENHANCER unavailable (%r), using the prompt as given." % (e,))
        return None
    out = out.strip().strip('"').replace("\n", " ").strip()
    if len(out) < 15:
        return None
    return out


def build_prompt(a, kind, n_refs=0):
    """Return (prompt, enhanced_bool). RAW: prefix or --raw skips the enhancer."""
    text = (a.prompt or "").strip()
    if not text:
        sys.exit("ERROR: no prompt. Run the command again with the user's exact words as the FIRST argument, for example: "
                 "python comfy.py image \"<the user's exact words>\" --size 9:16  (do not pass --ref; chat attachments are found automatically)")
    k = text.upper().find("RAW:")
    if k >= 0:
        return text[k + 4:].strip(), False
    if getattr(a, "raw", False):
        return text, False
    out = enhance(kind, text, n_refs)
    if out:
        print("PROMPT:", out)
        return out, True
    return text, False


def cmd_inbox(a):
    fs = all_attachments()
    fs.sort(key=os.path.getmtime, reverse=True)
    now = time.time()
    print("Newest attachments (newest first). Use the ones from the current request as --ref:")
    for f in fs[:a.n]:
        print("%5.1f min ago | %s" % ((now - os.path.getmtime(f)) / 60.0, f))


def main():
    p = argparse.ArgumentParser(prog="comfy.py")
    s = p.add_subparsers(dest="cmd")
    i = s.add_parser("image", help="image from text (or with --ref: same as edit)")
    i.add_argument("prompt", nargs="?", default="")
    i.add_argument("--raw", action="store_true", help="use the prompt exactly, no rewriting")
    i.add_argument("--size", help="WxH like 1344x768, or a ratio like 16:9")
    i.add_argument("--ref", help="optional reference image (runs edit)")
    i.add_argument("--strength", type=float, default=0.6, help="ignored")
    i.add_argument("--count", type=int, default=1)
    i.add_argument("--seed", type=int)
    i.add_argument("--steps", type=int, default=8)
    i.add_argument("--wait", type=int, default=100)
    e = s.add_parser("edit", help="edit/combine/restyle 1-10 attached images")
    e.add_argument("prompt", nargs="?", default="")
    e.add_argument("--raw", action="store_true", help="use the prompt exactly, no rewriting")
    e.add_argument("--ref", action="append", required=True, help="image file; repeat for more; the FIRST is the base image")
    e.add_argument("--size", help="WxH or ratio; omit to keep the first image's shape")
    e.add_argument("--seed", type=int)
    e.add_argument("--steps", type=int, default=25)
    e.add_argument("--wait", type=int, default=100)
    v = s.add_parser("video")
    v.add_argument("prompt", nargs="?", default="")
    v.add_argument("--raw", action="store_true", help="use the prompt exactly, no rewriting")
    v.add_argument("--image", help="optional start image file (image-to-video)")
    v.add_argument("--size", help="WxH like 960x544, or a ratio like 9:16")
    v.add_argument("--seconds", type=float, default=3.0, help="1 to 5")
    v.add_argument("--seed", type=int)
    v.add_argument("--steps", type=int, default=0, help="0 = model default")
    v.add_argument("--small", action="store_true", help="force the fast 5B model")
    v.add_argument("--wait", type=int, default=240)
    n = s.add_parser("inbox", help="list newest chat attachments with full paths")
    n.add_argument("--n", type=int, default=8)
    r = s.add_parser("result")
    r.add_argument("job")
    r.add_argument("--wait", type=int, default=100)
    a = p.parse_args()
    if a.cmd == "image":
        cmd_image(a)
    elif a.cmd == "edit":
        cmd_edit(a)
    elif a.cmd == "video":
        cmd_video(a)
    elif a.cmd == "inbox":
        cmd_inbox(a)
    elif a.cmd == "result":
        cmd_result(a)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
