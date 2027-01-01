import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { startSession } from "../auth/session";
import { http } from "./client";
import type { Profile, Tokens } from "./types";

export interface Credentials {
  email: string;
  password: string;
}

export interface Registration extends Credentials {
  first_name: string;
  last_name: string;
}

export async function requestTokens(credentials: Credentials): Promise<Tokens> {
  return (await http.post<Tokens>("/auth/token", credentials)).data;
}

/** Ask the server to cancel this login. The browser forgets it in any case, so a failure is not shown. */
export async function cancelLogin(refreshToken: string): Promise<void> {
  try {
    await http.post("/auth/logout", { refresh: refreshToken });
  } catch {
    // The login then ends by itself within a day.
  }
}

export async function registerAccount(details: Registration): Promise<void> {
  await http.post("/auth/register", details);
}

/** Ask for the email with the link. The answer is the same when the address has no account. */
export async function requestPasswordLink(email: string): Promise<void> {
  await http.post("/auth/password/forgot", { email });
}

export async function resetPassword(details: { token: string; new_password: string }): Promise<void> {
  await http.post("/auth/password/reset", details);
}

export function useConfirmEmail() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (token: string) => {
      await http.post("/auth/email/confirm", { token });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["profile"] }),
  });
}

export function useResendConfirmation() {
  return useMutation({
    mutationFn: async () => {
      await http.post("/auth/email/resend");
    },
  });
}

export function useProfile() {
  return useQuery({
    queryKey: ["profile"],
    queryFn: async () => (await http.get<Profile>("/auth/me")).data,
  });
}

/** Only these fields can be changed. */
export type ProfileChanges = Pick<Profile, "first_name" | "last_name" | "target_title" | "experience_level">;

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (changes: ProfileChanges) => (await http.patch<Profile>("/auth/me", changes)).data,
    onSuccess: (profile) => queryClient.setQueryData(["profile"], profile),
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: async (passwords: { current_password: string; new_password: string }) =>
      (await http.post<Tokens>("/auth/password", passwords)).data,
    // The old tokens have just stopped working.
    onSuccess: startSession,
  });
}

/** Erases the account with everything in it. */
export function useDeleteAccount() {
  return useMutation({
    mutationFn: async (password: string) => {
      await http.post("/auth/me/delete", { password });
    },
  });
}
