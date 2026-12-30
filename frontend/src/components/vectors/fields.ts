/** What the map can be filtered and coloured by. The backend sends the values and counts. */
export type Field = "topic" | "folder" | "kind";

export const FIELDS: { key: Field; label: string }[] = [
  { key: "topic", label: "Topic" },
  { key: "folder", label: "Folder" },
  { key: "kind", label: "File type" },
];

export const PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#76b7b2", "#edc948", "#ff9da7", "#9c755f", "#86bcb6"];
export const OTHER = "#8c959f"; // files in no group

/** A colour for every group: the palette first, then hues spread apart by the golden angle. */
export function colourFor(index: number): string {
  if (index < PALETTE.length) return PALETTE[index];
  const hue = Math.round((index * 137.508) % 360);
  return `hsl(${hue}, ${index % 2 ? 70 : 50}%, ${index % 3 === 0 ? 70 : index % 3 === 1 ? 55 : 42}%)`;
}
