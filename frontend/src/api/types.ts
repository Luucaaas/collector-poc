// Response types, from docs/02-architecture/contrats.md. Amounts are decimal
// strings ("120.00"): they are never converted to numbers for computation.

export interface Category {
  id: string;
  name: string;
  slug: string;
  created_at: string;
}

export interface Shop {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  seller_type: string;
  created_at: string;
}

export type ArticleStatus = "PUBLISHED" | "REJECTED";

export interface Article {
  id: string;
  shop_id: string;
  category_id: string;
  seller_id: string;
  title: string;
  description: string;
  photo_urls: string[];
  price: string;
  shipping_fee: string;
  currency: string;
  status: ArticleStatus;
  rejection_reasons: string[];
  created_at: string;
}

export interface PriceHistoryEntry {
  old_price: string;
  new_price: string;
  changed_by: string;
  changed_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export type NotificationType = "NEW_ARTICLE" | "PRICE_CHANGED";

export interface Interests {
  category_ids: string[];
}

export interface Preferences {
  new_article: boolean;
  price_changed: boolean;
}

export interface AppNotification {
  id: string;
  type: NotificationType;
  article_id: string;
  content: Record<string, string>;
  created_at: string;
}

export type ConversationRole = "BUYER" | "SELLER";

export interface ChatMessage {
  id: string;
  body: string;
  /** Written by the signed-in user: the API never returns the author's identifier. */
  mine: boolean;
  created_at: string;
}

export interface Conversation {
  id: string;
  article_id: string;
  article_title: string;
  shop_name: string;
  my_role: ConversationRole;
  last_message: ChatMessage;
  created_at: string;
}

/** RFC 9457 error body (application/problem+json), contrats.md §1.3. */
export interface ProblemDetails {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  errors?: { field?: string; code?: string }[];
  correlation_id?: string;
}

/** Body of POST /articles (amounts as decimal strings). */
export interface ArticleCreateBody {
  shop_id: string;
  category_id: string;
  title: string;
  description: string;
  photo_urls: string[];
  price: string;
  shipping_fee: string;
  currency: "EUR";
}
