const options = [
  ["current", "Текущий"],
  ["bricolage", "Bricolage Grotesque"],
  ["instrument", "Instrument Serif"],
  ["barlow", "Barlow Condensed"],
];
const url = new URL(location.href);
const requested = url.searchParams.get("fonts");
const selected = options.some(([key]) => key === requested) ? requested : "bricolage";
const intro = document.querySelector(".intro");
const styles = document.createElement("link");
styles.rel = "stylesheet";
styles.href = new URL("./picker.css", import.meta.url).href;
document.head.append(styles);

const picker = document.createElement("fieldset");
picker.className = "font-picker";
picker.lang = "ru";
const legend = document.createElement("legend");
legend.textContent = "Шрифт имени";
picker.append(legend);

for (const [key, name] of options) {
  const label = document.createElement("label");
  const radio = document.createElement("input");
  radio.type = "radio";
  radio.name = "name-font";
  radio.value = key;
  radio.checked = key === selected;
  label.append(radio, name);
  picker.append(label);
}
intro.dataset.font = selected;
intro.after(picker);
picker.addEventListener("change", (event) => {
  intro.dataset.font = event.target.value;
  url.searchParams.set("fonts", event.target.value);
  history.replaceState(null, "", url);
});
