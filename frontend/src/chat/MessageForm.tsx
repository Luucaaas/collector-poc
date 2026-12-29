import { Alert, AlertTitle, Button, Stack, TextField } from "@mui/material";
import { useState, type FormEvent } from "react";
import { CONTACT_EMAIL, detectContact } from "../contact";
import { MESSAGE_MAX, messageLength } from "./messages";

interface Props {
  /** Accessible name of the form. */
  label: string;
  draft: string;
  onDraftChange: (draft: string) => void;
  /** Sends the trimmed text; the caller keeps or clears the draft. */
  onSend: (body: string) => void;
  pending: boolean;
  /** French message of the last refusal, or null. */
  error: string | null;
  autoFocus?: boolean;
}

/** Message input. The warning about contact details is only a hint: the server decides. */
export function MessageForm({ label, draft, onDraftChange, onSend, pending, error, autoFocus }: Props) {
  const [emptyAttempt, setEmptyAttempt] = useState(false);
  const length = messageLength(draft);
  const tooLong = length > MESSAGE_MAX;
  const empty = emptyAttempt && length === 0;
  const contact = detectContact(draft);

  function submit(event: FormEvent) {
    event.preventDefault();
    setEmptyAttempt(length === 0);
    if (length === 0 || tooLong || pending) return;
    onSend(draft.trim());
  }

  return (
    <Stack component="form" spacing={1.5} onSubmit={submit} noValidate aria-label={label}>
      <TextField
        label="Votre message"
        value={draft}
        onChange={(e) => onDraftChange(e.target.value)}
        multiline
        minRows={2}
        maxRows={8}
        autoFocus={autoFocus}
        error={empty || tooLong}
        helperText={
          empty
            ? "Écrivez un message avant de l'envoyer."
            : `${length}/${MESSAGE_MAX} caractères. Sans adresse email ni numéro de téléphone.`
        }
        slotProps={{ htmlInput: { readOnly: pending } }}
      />
      {contact.length > 0 && (
        <Alert severity="warning" role="status">
          <AlertTitle>Ce message serait refusé</AlertTitle>
          Le texte semble contenir {contact.map((c) => (c === CONTACT_EMAIL ? "une adresse email" : "un numéro de téléphone")).join(" et ")}.
          Les échanges passent par la plateforme : retirez ces coordonnées avant d'envoyer.
        </Alert>
      )}
      {error && (
        <Alert severity="error">
          <AlertTitle>Message non envoyé</AlertTitle>
          {error}
        </Alert>
      )}
      <Button type="submit" variant="contained" disabled={pending} sx={{ alignSelf: { xs: "stretch", sm: "flex-end" } }}>
        {pending ? "Envoi…" : "Envoyer"}
      </Button>
    </Stack>
  );
}
