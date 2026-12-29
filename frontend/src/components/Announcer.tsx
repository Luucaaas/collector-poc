import { Box } from "@mui/material";
import type { ReactNode } from "react";

/** Polite live region, invisible on screen: screen readers announce each new text put in it. */
export function Announcer({ children }: { children: ReactNode }) {
  return (
    <Box
      role="status"
      aria-live="polite"
      sx={{ position: "absolute", width: "1px", height: "1px", overflow: "hidden", clipPath: "inset(50%)", whiteSpace: "nowrap" }}
    >
      {children}
    </Box>
  );
}
