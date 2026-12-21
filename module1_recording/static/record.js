/* ReadyTalk Module 1: consent, camera and microphone recording, upload.
   Flow: setup -> consent -> record -> review -> upload -> /analyse?recording=<id> */
(() => {
  const MIN_SEC = 180;  // 3 minutes
  const MAX_SEC = 300;  // 5 minutes: recording stops by itself here
  const $ = (id) => document.getElementById(id);
  const STEPS = ["setup", "consent", "record", "review"];

  // ---------- all error text in one place ----------
  const ERRORS = {
    NotAllowedError: "Camera or microphone access was blocked. Allow both in your browser's address bar, then try again.",
    NotFoundError: "No camera or microphone was found. Connect one and try again.",
    NotReadableError: "Your camera or microphone is being used by another app. Close it and try again.",
    OverconstrainedError: "Your camera could not start with these settings. Try another camera.",
    UNSUPPORTED_BROWSER: "This browser cannot record video. Use a recent version of Chrome, Edge, Firefox or Safari.",
    INSECURE: "Recording only works on localhost or HTTPS.",
    DEVICE_LOST: "Your camera or microphone disconnected, so the recording stopped. Record again.",
    RECORDER_FAILED: "The recording stopped because of an error. Record again.",
    NO_DATA: "Nothing was recorded. Record again.",
    BAD_TIME: "Enter your allocated time as a number between 3 and 5 minutes.",
    NETWORK: "The upload failed. Check your connection and press Save and analyse again.",
    SIGN_IN: "Please sign in first.",
    GENERIC: "Something went wrong. Try again.",
  };

  let user = null;
  let stream = null;
  let recorder = null;
  let chunks = [];
  let blob = null;
  let objectUrl = null;
  let timerId = null;
  let startedAt = 0;
  let elapsed = 0;       // seconds, from our own timer
  let allocatedSec = 240;
  let consentAt = null;

  function showError(text) {
    const box = $("error");
    box.textContent = text;
    box.classList.remove("hidden");
  }
  function clearError() { $("error").classList.add("hidden"); }

  function show(step) {
    STEPS.forEach((s) => $("step-" + s).classList.toggle("hidden", s !== step));
  }

  const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;

  function pickMimeType() {
    const options = ["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm", "video/mp4"];
    return options.find((t) => MediaRecorder.isTypeSupported(t)) || "";
  }

  function stopStream() {
    if (stream) stream.getTracks().forEach((t) => t.stop());
    stream = null;
    $("preview").srcObject = null;
  }

  function stopTimer() { clearInterval(timerId); timerId = null; }

  function resetRecording() {
    stopTimer();
    if (recorder && recorder.state !== "inactive") {
      recorder.onstop = null;
      recorder.stop();
    }
    recorder = null;
    chunks = [];
    blob = null;
    elapsed = 0;
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    $("playback").removeAttribute("src");
    $("timer").textContent = "0:00";
  }

  function backToSetup() {
    resetRecording();
    stopStream();
    clearError();
    $("agree-box").checked = false;
    $("agree").disabled = true;
    show("setup");
  }

  // ---------- step 1: setup ----------
  function onStart() {
    clearError();
    const minutes = parseFloat($("allocated").value);
    if (!(minutes >= 3 && minutes <= 5)) return showError(ERRORS.BAD_TIME);
    allocatedSec = Math.round(minutes * 60);
    if (!window.isSecureContext) return showError(ERRORS.INSECURE);
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) return showError(ERRORS.UNSUPPORTED_BROWSER);
    show("consent");  // consent shows every time a recording starts
  }

  // ---------- step 2: consent, then ask for the camera ----------
  async function onAgree() {
    clearError();
    consentAt = new Date().toISOString();
    $("agree").disabled = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: true });
    } catch (err) {
      $("agree").disabled = false;
      return showError(ERRORS[err.name] || ERRORS.GENERIC);
    }
    $("preview").srcObject = stream;
    $("record").classList.remove("hidden");
    $("stop").classList.add("hidden");
    $("hint").textContent = "Check that your face and shoulders are in view, then press Record.";
    show("record");
  }

  // ---------- step 3: record ----------
  function onRecord() {
    clearError();
    chunks = [];
    const mimeType = pickMimeType();
    try {
      recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    } catch (e) {
      return showError(ERRORS.UNSUPPORTED_BROWSER);
    }
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    recorder.onerror = () => { abortWith(ERRORS.RECORDER_FAILED); };
    recorder.onstop = finishRecording;
    stream.getTracks().forEach((t) => { t.onended = () => abortWith(ERRORS.DEVICE_LOST); });

    recorder.start(1000);
    startedAt = performance.now();
    $("record").classList.add("hidden");
    $("stop").classList.remove("hidden");
    $("stop").disabled = true;
    $("hint").textContent = "You can stop after 3:00. Recording stops by itself at 5:00.";
    timerId = setInterval(tick, 250);
  }

  function tick() {
    elapsed = (performance.now() - startedAt) / 1000;
    $("timer").textContent = clock(elapsed);
    $("stop").disabled = elapsed < MIN_SEC;
    if (elapsed >= MAX_SEC) onStop();
  }

  function onStop() {
    if (!recorder || recorder.state === "inactive") return;
    elapsed = Math.min((performance.now() - startedAt) / 1000, MAX_SEC);
    stopTimer();
    recorder.stop();  // finishRecording runs from onstop
  }

  // Stop everything and go back to the setup step with a message.
  function abortWith(message) {
    backToSetup();
    showError(message);
  }

  function finishRecording() {
    stopStream();
    if (!chunks.length) return abortWith(ERRORS.NO_DATA);
    blob = new Blob(chunks, { type: recorder.mimeType || "video/webm" });
    if (!blob.size) return abortWith(ERRORS.NO_DATA);
    objectUrl = URL.createObjectURL(blob);
    $("playback").src = objectUrl;
    $("summary").textContent = `Length ${clock(elapsed)}. Allocated ${clock(allocatedSec)}.`;
    $("progress-box").classList.add("hidden");
    $("upload").disabled = false;
    show("review");
  }

  // ---------- step 4: review and upload ----------
  function onUpload() {
    clearError();
    if (!blob) return;
    const form = new FormData();
    const ext = blob.type.includes("mp4") ? "mp4" : "webm";
    form.append("user_id", user.id);
    form.append("consent", "true");
    form.append("consent_at", consentAt);
    form.append("allocated_sec", String(allocatedSec));
    form.append("client_duration", elapsed.toFixed(1));
    form.append("file", blob, `practice.${ext}`);

    $("upload").disabled = true;
    $("progress-box").classList.remove("hidden");
    $("progress-label").textContent = "Uploading…";
    $("progress").value = 0;

    const xhr = new XMLHttpRequest();  // fetch cannot report upload progress
    xhr.open("POST", "/api/recordings");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) $("progress").value = (e.loaded / e.total) * 100;
    };
    xhr.upload.onload = () => { $("progress-label").textContent = "Checking your recording…"; };
    xhr.onerror = xhr.ontimeout = () => {
      $("progress-box").classList.add("hidden");
      $("upload").disabled = false;
      showError(ERRORS.NETWORK);
    };
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch (e) {}
      if (xhr.status === 201) {
        location.href = `/analyse?recording=${data.recording_id}`;
        return;
      }
      $("progress-box").classList.add("hidden");
      const message = data.detail && data.detail.message;
      showError(message || ERRORS.GENERIC);
      // A failed check means this file will never pass, so the person has to record again.
      // A network or server problem can be retried with the same file.
      $("upload").disabled = xhr.status >= 400 && xhr.status < 500;
    };
    xhr.send(form);
  }

  // ---------- start-up ----------
  document.addEventListener("DOMContentLoaded", async () => {
    $("start").onclick = onStart;
    $("agree-box").onchange = (e) => { $("agree").disabled = !e.target.checked; };
    $("agree").onclick = onAgree;
    $("decline").onclick = backToSetup;
    $("record").onclick = onRecord;
    $("stop").onclick = onStop;
    $("cancel").onclick = backToSetup;
    $("again").onclick = backToSetup;
    $("discard").onclick = backToSetup;  // the recording only exists in the browser until it is uploaded
    $("upload").onclick = onUpload;

    try {
      user = await ReadyTalk.ready;
    } catch (e) {
      return showError(e.message || ERRORS.GENERIC);
    }
    if (!user) {
      location.href = "/";
      return;
    }
    show("setup");
  });

  // Never leave the camera light on when the person leaves.
  window.addEventListener("pagehide", () => { resetRecording(); stopStream(); });
})();