import type { ProblemDetails } from "./types";

/** Error returned by the API (status > 0) or network error (status 0). */
export class ApiError extends Error {
  readonly status: number;
  readonly codes: string[];
  readonly fields: { field?: string; code?: string }[];
  readonly correlationId?: string;

  constructor(status: number, problem?: ProblemDetails) {
    super(problem?.detail ?? problem?.title ?? `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.fields = problem?.errors ?? [];
    this.codes = this.fields.flatMap((e) => (e.code ? [e.code] : []));
    this.correlationId = problem?.correlation_id;
  }
}

/** Business codes of the contract (contrats.md §2) and generic Pydantic validation codes. */
const CODE_MESSAGES: Record<string, string> = {
  CONTACT_EMAIL: "Le texte ne doit contenir aucune adresse email.",
  CONTACT_PHONE: "Le texte ne doit contenir aucun numéro de téléphone.",
  ARTICLE_NOT_FOUND: "Cet article n'est plus disponible : vous ne pouvez pas contacter le vendeur.",
  OWN_ARTICLE: "Cet article est le vôtre : vous ne pouvez pas vous écrire à vous-même.",
  SHOP_NOT_FOUND: "La boutique choisie n'existe pas.",
  CATEGORY_NOT_FOUND: "La catégorie choisie n'existe pas.",
  TOO_MANY_CATEGORIES: "Vous ne pouvez pas choisir plus de 20 catégories.",
  NAME_ALREADY_USED: "Ce nom est déjà utilisé ou trop proche d'un nom existant.",
  NAME_INVALID: "Ce nom est invalide : il doit contenir au moins une lettre ou un chiffre.",
  MISSING: "champ obligatoire",
  STRING_TOO_SHORT: "texte trop court",
  STRING_TOO_LONG: "texte trop long",
  VALUE_ERROR: "valeur invalide",
  EXTRA_FORBIDDEN: "champ non autorisé",
  UUID_PARSING: "identifiant invalide",
};

/** Message of a known code; `Object.hasOwn` rules out inherited keys (`constructor`, `toString`...). */
function messageFor(code: string | undefined): string | undefined {
  return code !== undefined && Object.hasOwn(CODE_MESSAGES, code) ? CODE_MESSAGES[code] : undefined;
}

/** French labels of the request body fields (contrats.md §2). */
const FIELD_LABELS: Record<string, string> = {
  name: "nom",
  description: "description",
  title: "titre",
  price: "prix",
  shipping_fee: "frais de port",
  photo_urls: "adresse de la photo",
  category_id: "catégorie",
  category_ids: "catégories",
  shop_id: "boutique",
  currency: "devise",
  new_article: "nouvel article",
  price_changed: "changement de prix",
  article_id: "article",
  body: "message",
};

/** Label of a field; the raw name is the fallback for an unknown field (e.g. "photo_urls.0" becomes "adresse de la photo"). */
function fieldLabel(field: string): string {
  const root = field.split(".")[0];
  return Object.hasOwn(FIELD_LABELS, root) ? FIELD_LABELS[root] : field;
}

const BUSINESS_CODES = [
  "CONTACT_EMAIL",
  "CONTACT_PHONE",
  "ARTICLE_NOT_FOUND",
  "OWN_ARTICLE",
  "SHOP_NOT_FOUND",
  "CATEGORY_NOT_FOUND",
  "TOO_MANY_CATEGORIES",
  "NAME_ALREADY_USED",
  "NAME_INVALID",
];

function validationMessage(error: ApiError): string {
  const business = [...new Set(error.codes.filter((c) => BUSINESS_CODES.includes(c)))];
  if (business.length > 0) return business.map((c) => CODE_MESSAGES[c]).join(" ");
  if (error.fields.length === 0) return "Les données saisies sont invalides.";
  const parts = error.fields.map((e) => {
    const reason = messageFor(e.code) ?? "valeur invalide";
    return e.field ? `${fieldLabel(e.field)} (${reason})` : reason;
  });
  return `Les données saisies sont invalides : ${parts.join(", ")}.`;
}

/** French message, meant for the user, for any error raised by the API. */
export function describeError(error: unknown, options: { conflict?: string } = {}): string {
  if (!(error instanceof ApiError)) return "Une erreur inattendue est survenue.";
  switch (error.status) {
    case 0:
      return "Impossible de joindre le serveur. Vérifiez votre connexion et réessayez.";
    case 401:
      return "Vous n'êtes pas connecté ou votre session a expiré. Reconnectez-vous.";
    case 403:
      return "Vous n'avez pas le droit d'effectuer cette action.";
    case 404:
      return "La ressource demandée est introuvable.";
    case 409: {
      const message = error.codes.map(messageFor).find((m) => m !== undefined);
      return message ?? options.conflict ?? "Cette opération est en conflit avec l'état actuel des données.";
    }
    case 422:
      return validationMessage(error);
    default:
      return error.status >= 500
        ? "Le serveur a rencontré une erreur. Réessayez plus tard."
        : `La requête a échoué (HTTP ${error.status}).`;
  }
}
