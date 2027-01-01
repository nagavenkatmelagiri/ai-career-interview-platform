import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { cancelLogin } from "../api/account";
import type { Tokens } from "../api/types";
import { clearDrafts } from "../utils/drafts";
import { AuthContext } from "./AuthContext";
import { clearSession, getRefreshToken, setSessionEndHandler, startSession } from "./session";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [isLoggedIn, setIsLoggedIn] = useState(() => getRefreshToken() !== null);
  const [hasExpired, setHasExpired] = useState(false);

  useEffect(() => {
    setSessionEndHandler(() => {
      queryClient.clear();
      setHasExpired(true);
      setIsLoggedIn(false);
    });
    return () => setSessionEndHandler(() => {});
  }, [queryClient]);

  function logIn(tokens: Tokens) {
    queryClient.clear(); // The next person must never see the last person's data.
    startSession(tokens);
    setHasExpired(false);
    setIsLoggedIn(true);
  }

  function logOut() {
    const token = getRefreshToken();
    if (token) void cancelLogin(token);
    clearSession();
    clearDrafts();
    queryClient.clear();
    setHasExpired(false);
    setIsLoggedIn(false);
  }

  return <AuthContext value={{ isLoggedIn, hasExpired, logIn, logOut }}>{children}</AuthContext>;
}
