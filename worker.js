export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const backendOrigin = (env.BACKEND_ORIGIN || "https://al-mawada.onrender.com").replace(/\/$/, "");

    // Proxy API and generated media/PDF routes directly to Render backend
    if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/media/")) {
      const targetUrl = `${backendOrigin}${url.pathname}${url.search}`;
      const headers = new Headers(request.headers);
      headers.delete("host");
      headers.set("x-forwarded-host", url.host);

      const hasBody = request.method !== "GET" && request.method !== "HEAD";
      const proxyReq = new Request(targetUrl, {
        method: request.method,
        headers,
        body: hasBody ? request.body : undefined,
        redirect: "manual",
      });

      return fetch(proxyReq);
    }

    // Friendly /admin route -> /admin.html static asset
    if (url.pathname === "/admin" || url.pathname === "/admin/") {
      const adminUrl = new URL("/admin.html", url.origin);
      return env.ASSETS.fetch(new Request(adminUrl, request));
    }

    // Serve static frontend files from Cloudflare edge
    return env.ASSETS.fetch(request);
  },
};
