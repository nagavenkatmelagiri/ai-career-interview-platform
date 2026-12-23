import { createContext, useContext } from "react";
import type { Tokens } from "../api/types";

export interface Auth {
  isLoggedIn: boolean;
  hasExpired: boolean; // True when the server ended the session, not the person.
  logIn: (tokens: Tokens) => void;
  logOut: () => void;
}

export const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside AuthProvider");
  return auth;
}
