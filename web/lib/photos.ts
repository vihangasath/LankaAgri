/* Photo registry. All images are from Wikimedia Commons under CC0 / CC BY / CC BY-SA; credited in the footer. */
export type Credit = { src: string; title: string; author: string; license: string; page: string };
const c = (src: string, title: string, author: string, license: string): Credit => ({
  src: `/photos/${src}`, title, author, license, page: `https://commons.wikimedia.org/wiki/File:${title.replace(/ /g, "_")}`,
});
export const CREDITS: Credit[] = [
  c("hero-paddy.jpg", "Paddy field in Sammanthurai, Ampara, Sri Lanka.JPG", "Anton Croos", "CC BY-SA 3.0"),
  c("onion.jpg", "Onion farm is ready for harvest.jpg", "Theepan1410", "CC BY-SA 4.0"),
  c("market.jpg", "Sri Lanka Kandy Market.jpg", "Angelo Juan Ramos", "CC BY 2.0"),
  c("maize.jpg", "Corn field in Šumadija.jpg", "Андрей Романенко", "CC BY-SA 4.0"),
  c("beans.jpg", "Purple and green beans plant.jpg", "Gwasheya", "CC0"),
  c("chilli.jpg", "Green Chilly.jpg", "Ramesh NG", "CC BY-SA 2.0"),
  c("farmers-paddy.jpg", "Farmers in a Paddy field.jpg", "Cwij66", "CC BY-SA 4.0"),
  c("early-job.jpg", "Early morning job.jpg", "BanduG", "CC BY-SA 4.0"),
  c("hills-tea.jpg", "Haputale, Sri Lanka, Tea plantations.jpg", "Vyacheslav Argenberg", "CC BY 4.0"),
  c("tea-picking.jpg", "Sri Lanka, Tea plantations, Nuwara Eliya, Picking tea leaves.jpg", "Vyacheslav Argenberg", "CC BY 4.0"),
];
export const PHOTO = {
  hero: "/photos/hero-paddy.jpg", market: "/photos/market.jpg", hills: "/photos/hills-tea.jpg",
  tea: "/photos/tea-picking.jpg", terrace: "/photos/early-job.jpg", farmers: "/photos/farmers-paddy.jpg",
};
export const CROP_PHOTOS: Record<string, string> = {
  paddy: "/photos/farmers-paddy.jpg", maize: "/photos/maize.jpg", big_onion: "/photos/onion.jpg",
  green_chilli: "/photos/chilli.jpg", beans: "/photos/beans.jpg",
};
