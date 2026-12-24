/** For getByText: finds a sentence that has elements inside, such as a drawn plate. */
export function sentence(text: string) {
  const has = (el: Element) => (el.textContent ?? '').replace(/\s+/g, ' ').includes(text);
  return (_: string, el: Element | null) => el !== null && has(el) && ![...el.children].some(has);
}
