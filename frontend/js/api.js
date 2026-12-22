const Api = (() => {
  const KEY = "fm_token";
  const read = (s) => { try { return s.getItem(KEY); } catch { return null; } };
  const token = () => read(localStorage) || read(sessionStorage);
  const base = () => window.FM_CONFIG.API_BASE.replace(/\/$/, "");

  // The phone stays signed in until the person logs out or removes the app's data.
  function setToken(value) {
    clearToken();
    try { localStorage.setItem(KEY, value); } catch { sessionStorage.setItem(KEY, value); }
  }
  function clearToken() {
    try { sessionStorage.removeItem(KEY); localStorage.removeItem(KEY); } catch { /* storage blocked */ }
  }
  function handle(status, payload) {
    if (payload && payload.success) return payload.data;
    const code = (payload && payload.error && payload.error.code) || "server_error";
    if (status === 401 && code === "unauthorized") { clearToken(); location.href = "login.html"; }
    const error = new Error(code);
    error.code = code;
    throw error;
  }
  async function request(method, path, body) {
    const headers = {};
    if (token()) headers.Authorization = "Bearer " + token();
    if (body && !(body instanceof FormData)) { headers["Content-Type"] = "application/json"; body = JSON.stringify(body); }
    let response;
    try {
      response = await fetch(base() + path, { method, headers, body });
    } catch {
      const error = new Error("network"); error.code = "network"; throw error;
    }
    return handle(response.status, await response.json().catch(() => null));
  }
  // fetch() cannot report upload progress, so uploads use XMLHttpRequest
  function upload(path, formData, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", base() + path);
      if (token()) xhr.setRequestHeader("Authorization", "Bearer " + token());
      xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
      xhr.onload = () => {
        let payload = null;
        try { payload = JSON.parse(xhr.responseText); } catch { /* not JSON */ }
        try { resolve(handle(xhr.status, payload)); } catch (e) { reject(e); }
      };
      xhr.onerror = () => { const e = new Error("network"); e.code = "network"; reject(e); };
      xhr.send(formData);
    });
  }
  return {
    token, setToken, clearToken, upload,
    image: (path) => (path ? base() + path : "assets/logo/fitmatcher-icon.svg"),
    get: (p) => request("GET", p), post: (p, b) => request("POST", p, b),
    put: (p, b) => request("PUT", p, b), del: (p) => request("DELETE", p),
  };
})();
