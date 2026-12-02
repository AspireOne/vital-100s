/** A text field's value from submitted form data. Throws when the form has no such field. */
export function formText(form: HTMLFormElement, name: string) {
  const value = new FormData(form).get(name);
  if (typeof value !== "string") throw new Error(`The form has no text field named ${name}.`);
  return value;
}
