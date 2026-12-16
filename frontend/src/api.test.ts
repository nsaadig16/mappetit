import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { AxiosError, type InternalAxiosRequestConfig } from "axios";

const store = new Map<string, string>();
Object.assign(globalThis, {
  localStorage: {
    getItem: (key: string) => store.get(key) ?? null,
    setItem: (key: string, value: string) => store.set(key, value),
    removeItem: (key: string) => store.delete(key),
  },
});
const { api, publicApi, getSession, setSession } = await import("./api.ts");

// Fake server: only the "new" access token is valid.
function reply(config: InternalAxiosRequestConfig, status: number, data: unknown) {
  const response = { config, status, data, statusText: "", headers: {} };
  if (status < 400) return response;
  throw new AxiosError("fail", undefined, config, null, response);
}
api.defaults.adapter = async (config) =>
  config.headers.Authorization === "Bearer new"
    ? reply(config, 200, "ok")
    : reply(config, 401, { error: { code: config.headers.Authorization === "Bearer old" ? "TOKEN_EXPIRED" : "INVALID_CREDENTIALS" } });

beforeEach(() => setSession({ access_token: "old", refresh_token: "r" }));

test("expired token: one shared refresh and the requests are repeated", async () => {
  let refreshes = 0;
  publicApi.defaults.adapter = async (config) => {
    refreshes++;
    return reply(config, 200, { access_token: "new" });
  };
  const responses = await Promise.all([api.get("/a"), api.get("/b")]);
  assert.deepEqual(responses.map((r) => r.data), ["ok", "ok"]);
  assert.equal(refreshes, 1);
  assert.equal(getSession()?.access_token, "new");
});

test("refresh rejected with 401: the session ends", async () => {
  publicApi.defaults.adapter = async (config) => reply(config, 401, {});
  await assert.rejects(api.get("/a"));
  assert.equal(getSession(), null);
});

test("refresh fails because the server is down: the session is kept", async () => {
  publicApi.defaults.adapter = async (config) => reply(config, 502, {});
  await assert.rejects(api.get("/a"));
  assert.equal(getSession()?.refresh_token, "r");
});

test("invalid token (deleted user): the session ends without refreshing", async () => {
  setSession({ access_token: "bad", refresh_token: "r" });
  await assert.rejects(api.get("/a"));
  assert.equal(getSession(), null);
});
