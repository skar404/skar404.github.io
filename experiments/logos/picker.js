const variants = new Map([
  ["pine", "На сосне"],
  ["vine", "На лиане"],
  ["crag", "На скале"],
  ["branch", "На ветке"],
  ["gecko", "Геккон"],
]);
const storageKey = "malina-logo-preview";
const header = document.querySelector(".site-header");
const mark = header.querySelector("img.studio-mark");
const defaultMarkURL = mark.src;
const imageURL = (id) => id === "gecko" ? defaultMarkURL : new URL(`./${id}.png`, import.meta.url).href;

const styles = document.createElement("link");
styles.rel = "stylesheet";
styles.href = new URL("./picker.css", import.meta.url).href;
document.head.append(styles);

const favicon = document.querySelector('link[rel="icon"]');

const panel = document.createElement("details");
panel.className = "logo-picker";
panel.lang = "ru";
panel.open = true;
panel.innerHTML = `
  <summary>Выбор логотипа</summary>
  <fieldset>
    <legend class="sr-only">Логотип для malina.page</legend>
    <div class="logo-options"></div>
  </fieldset>`;
header.after(panel);

const options = panel.querySelector(".logo-options");
for (const [id, name] of variants) {
  const label = document.createElement("label");
  const input = document.createElement("input");
  input.type = "radio";
  input.name = "logo";
  input.value = id;
  const thumbnail = new Image(52, 52);
  thumbnail.src = imageURL(id);
  thumbnail.alt = "";
  label.append(thumbnail, document.createTextNode(name), input);
  options.append(label);
}

function displayLogo(id) {
  mark.src = imageURL(id);
  favicon.href = mark.src;
  options.querySelector(`input[value="${id}"]`).checked = true;
  const url = new URL(location.href);
  url.searchParams.set("logos", id);
  history.replaceState(null, "", url);
  try { localStorage.setItem(storageKey, id); } catch {}
}

let selected = new URL(location.href).searchParams.get("logos");
if (!variants.has(selected)) {
  try { selected = localStorage.getItem(storageKey); } catch {}
}
displayLogo(variants.has(selected) ? selected : "gecko");

options.addEventListener("change", (event) => {
  const id = event.target.value;
  if (variants.has(id)) displayLogo(id);
});
