export interface ShoppingListItem {
  id: string;
  text: string;
  category: string | null;
  checked: boolean;
}

export const SHOPPING_LIST_STORAGE_KEY = "santoahorro:shopping-list:v1";

export function readShoppingListItems(): ShoppingListItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(SHOPPING_LIST_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter(
        (item): item is ShoppingListItem =>
          Boolean(item) &&
          typeof item === "object" &&
          typeof (item as ShoppingListItem).id === "string" &&
          typeof (item as ShoppingListItem).text === "string",
      )
      .map((item) => ({
        id: item.id,
        text: item.text,
        category: typeof item.category === "string" && item.category ? item.category : null,
        checked: Boolean(item.checked),
      }));
  } catch {
    return [];
  }
}

export function getUncheckedListCategories(): Set<string> {
  const categories = new Set<string>();
  for (const item of readShoppingListItems()) {
    if (!item.checked && item.category) {
      categories.add(item.category);
    }
  }
  return categories;
}
