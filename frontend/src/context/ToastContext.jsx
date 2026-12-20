import { useContext } from "react";
import { ToastContextObject } from "./toastContextObject";

// ─── Hook ─────────────────────────────────────────────────────────────────────
export const useToast = () => {
  const ctx = useContext(ToastContextObject);
  if (!ctx) throw new Error("useToast must be inside <ToastProvider>");
  return ctx;
};
