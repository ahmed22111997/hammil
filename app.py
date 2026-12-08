import os, re, time, glob, shutil, uuid, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, HTTPException, Query
from fastapi import Request
from fastapi.responses import FileResponse, RedirectResponse
from i18n import LANGS
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import yt_dlp
from yt_dlp.utils import download_range_func

app = FastAPI(title="Hammil Downloader")
MAX_FILESIZE = int(os.getenv("MAX_FILESIZE_MB", "500")) * 1024 * 1024
JOB_TTL = int(os.getenv("JOB_TTL_MIN", "30")) * 60
pool = ThreadPoolExecutor(max_workers=int(os.getenv("WORKERS", "3")))
jobs: dict[str, dict] = {}
lock = threading.Lock()


def check_url(url: str):
    if not re.match(r"^https?://", url or ""):
        raise HTTPException(400, "E_BADURL")


def short_err(e: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).replace("ERROR: ", "")
    if "Unsupported URL" in msg:
        return "E_UNSUPPORTED"
    if "Private" in msg or "login" in msg.lower() or "sign in" in msg.lower():
        return "E_PRIVATE"
    if "max_filesize" in msg or "larger than" in msg:
        return "E_TOOLARGE"
    print("download error:", msg[:300], flush=True)
    return "E_FAILED"


# ---------- info ----------
@app.get("/api/info")
def info(url: str = Query(...)):
    check_url(url)
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True, "skip_download": True}) as ydl:
            d = ydl.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, short_err(e))
    fmts = d.get("formats") or []
    heights = sorted({f["height"] for f in fmts
                      if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)
    has_video = bool(heights) or not fmts or any(f.get("vcodec") != "none" for f in fmts)
    return {
        "title": d.get("title"),
        "thumbnail": d.get("thumbnail"),
        "duration": d.get("duration"),
        "uploader": d.get("uploader") or d.get("channel"),
        "site": d.get("extractor_key"),
        "views": d.get("view_count"),
        "has_video": has_video,
        "qualities": [h for h in heights if h <= 2160][:6],
        "subtitles": sorted((d.get("subtitles") or {}).keys())[:20],
    }


# ---------- jobs ----------
class JobReq(BaseModel):
    url: str
    kind: str = "video"          # video | audio
    height: int = 0
    audio_format: str = "mp3"    # mp3 | m4a
    start: float | None = None   # seconds, for clipping
    end: float | None = None


def run_job(jid: str, req: JobReq):
    job = jobs[jid]
    tmp = job["dir"]

    def hook(p):
        if p["status"] == "downloading":
            total = p.get("total_bytes") or p.get("total_bytes_estimate") or 0
            done = p.get("downloaded_bytes") or 0
            job.update(status="downloading",
                       percent=round(done * 100 / total, 1) if total else None,
                       speed=p.get("speed"), eta=p.get("eta"),
                       downloaded=done, total=total)
        elif p["status"] == "finished":
            job.update(status="processing", percent=100)

    def pp_hook(p):
        if p["status"] == "started":
            job.update(status="processing")

    opts = {
        "quiet": True, "noplaylist": True, "noprogress": True,
        "outtmpl": os.path.join(tmp, "%(title).80s.%(ext)s"),
        "max_filesize": MAX_FILESIZE,
        "progress_hooks": [hook], "postprocessor_hooks": [pp_hook],
    }
    if req.kind == "audio":
        fmt = req.audio_format if req.audio_format in ("mp3", "m4a") else "mp3"
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": fmt,
                                   "preferredquality": "192"}]
    else:
        h = f"[height<={req.height}]" if req.height else ""
        opts["format"] = f"bv*{h}[ext=mp4]+ba[ext=m4a]/b{h}[ext=mp4]/bv*{h}+ba/b{h}/b"
        opts["merge_output_format"] = "mp4"

    if req.start is not None or req.end is not None:
        s = max(0.0, req.start or 0.0)
        e = req.end if req.end and req.end > s else float("inf")
        opts["download_ranges"] = download_range_func(None, [(s, e)])
        opts["force_keyframes_at_cuts"] = True

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([req.url])
        files = [f for f in glob.glob(os.path.join(tmp, "*"))
                 if not f.endswith((".part", ".ytdl", ".temp"))]
        if not files:
            raise RuntimeError("E_TOOLARGE")
        path = max(files, key=os.path.getsize)
        job.update(status="done", percent=100, file=path,
                   filename=os.path.basename(path), size=os.path.getsize(path))
    except Exception as e:
        job.update(status="error", error=short_err(e))


@app.post("/api/jobs")
def create_job(req: JobReq):
    check_url(req.url)
    jid = uuid.uuid4().hex
    jobs[jid] = {"status": "queued", "percent": 0, "created": time.time(),
                 "dir": tempfile.mkdtemp(prefix="dl_")}
    pool.submit(run_job, jid, req)
    return {"id": jid}


@app.get("/api/jobs/{jid}")
def job_status(jid: str):
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, "E_EXPIRED")
    return {k: v for k, v in job.items() if k not in ("dir", "file", "created")}


@app.get("/api/jobs/{jid}/file")
def job_file(jid: str):
    job = jobs.get(jid)
    if not job or job.get("status") != "done" or not os.path.exists(job.get("file", "")):
        raise HTTPException(404, "E_EXPIRED")
    return FileResponse(job["file"], filename=job["filename"])


def janitor():
    while True:
        time.sleep(60)
        now = time.time()
        for jid, job in list(jobs.items()):
            if now - job["created"] > JOB_TTL:
                shutil.rmtree(job["dir"], ignore_errors=True)
                jobs.pop(jid, None)


threading.Thread(target=janitor, daemon=True).start()

@app.get("/", include_in_schema=False)
def root(request: Request):
    """Send each visitor to their own language; keep share-target params (?url=/?text=)."""
    lang = "en"
    for part in request.headers.get("accept-language", "").split(","):
        code = part.split(";")[0].strip().lower()[:2]
        if code in LANGS:
            lang = code
            break
    q = request.url.query
    return RedirectResponse(f"/{lang}/" + (f"?{q}" if q else ""), status_code=302,
                            headers={"Vary": "Accept-Language"})


app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True),
          name="static")
