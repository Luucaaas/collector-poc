import { Box, Paper, Typography } from "@mui/material";
import { useLayoutEffect, useRef } from "react";
import type { ChatMessage } from "../api/types";
import { formatDateTime } from "../format";

/** Distance to the bottom (px) under which the reader is considered to follow the conversation. */
const FOLLOW_MARGIN = 40;

interface Props {
  /** Oldest first. */
  messages: ChatMessage[];
  /** Name shown on the messages of the other participant. */
  otherName: string;
}

/**
 * Scrollable thread. It follows new messages only when the reader is already at the bottom (or has just
 * written); otherwise the message being read does not move, including when older ones are added above.
 * Message bodies are rendered as text nodes, never as HTML.
 */
export function MessageThread({ messages, otherName }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const previous = useRef({ firstId: "", lastId: "", height: 0, top: 0, atBottom: true });

  const remember = () => {
    const element = box.current;
    if (!element) return;
    const { scrollHeight, scrollTop, clientHeight } = element;
    previous.current.height = scrollHeight;
    previous.current.top = scrollTop;
    previous.current.atBottom = scrollHeight - scrollTop - clientHeight <= FOLLOW_MARGIN;
  };

  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    const before = previous.current;
    const first = messages[0];
    const last = messages.at(-1);
    const added = !!last && last.id !== before.lastId;
    if (added && (before.atBottom || last.mine)) {
      element.scrollTop = element.scrollHeight;
    } else if (before.firstId && first?.id !== before.firstId) {
      element.scrollTop = before.top + (element.scrollHeight - before.height);
    }
    before.firstId = first?.id ?? "";
    before.lastId = last?.id ?? "";
    remember();
  }, [messages]);

  return (
    <Box
      ref={box}
      onScroll={remember}
      role="region"
      aria-label="Fil de la conversation"
      tabIndex={0}
      sx={{ maxHeight: "55vh", overflowY: "auto", overflowAnchor: "none", p: 0.5 }}
    >
      <Box component="ol" sx={{ listStyle: "none", m: 0, p: 0, display: "flex", flexDirection: "column", gap: 1.5 }}>
        {messages.map((message) => (
          <Box component="li" key={message.id} sx={{ alignSelf: message.mine ? "flex-end" : "flex-start", maxWidth: "85%" }}>
            <Paper
              variant="outlined"
              sx={{
                px: 2,
                py: 1,
                ...(message.mine && { bgcolor: "primary.main", color: "primary.contrastText", borderColor: "primary.main" }),
              }}
            >
              <Typography variant="caption" component="p" sx={{ fontWeight: 700 }}>
                {message.mine ? "Vous" : otherName} · <time dateTime={message.created_at}>{formatDateTime(message.created_at)}</time>
              </Typography>
              <Typography sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{message.body}</Typography>
            </Paper>
          </Box>
        ))}
      </Box>
    </Box>
  );
}
