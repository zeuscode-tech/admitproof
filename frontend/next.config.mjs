const target = (process.env.ADMITPROOF_API_ORIGIN || "http://127.0.0.1:8000").replace(/\/$/, "");
if (!/^https?:\/\//.test(target)) throw new Error("ADMITPROOF_API_ORIGIN must be an HTTP origin.");
export default {
  poweredByHeader: false,
  async rewrites() { return [{ source: "/v1/:path*", destination: target + "/v1/:path*" }, { source: "/v3/:path*", destination: target + "/v3/:path*" }]; },
  async headers() { return [{source:"/:path*",headers:[{key:"Referrer-Policy",value:"no-referrer"},{key:"X-Content-Type-Options",value:"nosniff"}]}]; }
};
