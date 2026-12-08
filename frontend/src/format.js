const number = new Intl.NumberFormat('en-US');

export const count = (value) => number.format(value);

export function clock(minutes) {
  const hour = Math.floor(minutes / 60);
  return `${String(hour).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
}

export function readableId(id) {
  return id.replaceAll('-', ' ').replace(/^./, (letter) => letter.toUpperCase());
}

export function skillLabel(skill) {
  return readableId(skill.replaceAll('_', '-'));
}

export function runtime(ms) {
  return ms >= 0.1 ? ms.toFixed(2) : ms.toFixed(3);
}
