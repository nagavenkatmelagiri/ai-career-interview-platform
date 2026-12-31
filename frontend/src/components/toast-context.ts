import { createContext, useContext } from "react";

/** Show a short message that disappears by itself, for something that has just worked. */
export type ShowToast = (title: string, detail?: string) => void;

export const ToastContext = createContext<ShowToast>(() => {});

export const useToast = () => useContext(ToastContext);
