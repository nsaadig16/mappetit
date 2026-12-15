import { useQuery } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";
import { api, getSession, getSessionText, getUserId, publicApi, setSession, subscribeSession, type User } from "./api.ts";

// True while there are tokens stored; the component updates when the user logs in or out.
export function useIsLoggedIn(): boolean {
  return useSyncExternalStore(subscribeSession, getSessionText) !== null;
}

// Profile of the logged-in user. The role comes from the API, not from the token.
export function useMe() {
  const session = getSession();
  const id = session ? getUserId(session) : "";
  return useQuery({
    queryKey: ["me", id],
    queryFn: async () => (await api.get<User>(`/users/${id}`)).data,
    enabled: id !== "",
  });
}

export async function login(username: string, password: string) {
  setSession((await publicApi.post("/auth/login", { username, password })).data);
}

// The local session ends even if the server cannot be reached to revoke the token.
export async function logout() {
  const session = getSession();
  setSession(null);
  if (session) await publicApi.post("/auth/logout", { refresh_token: session.refresh_token }).catch(() => {});
}
