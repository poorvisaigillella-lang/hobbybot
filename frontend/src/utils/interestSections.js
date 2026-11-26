import { BookOpen, Film, Gamepad2, Music, Palette, Sparkles } from 'lucide-react'

/**
 * The interest-collection sections used by Profile Setup and My Interests.
 * Preference option values match tags in the catalog, so they also feed the recommender.
 */
export const INTEREST_SECTIONS = [
  {
    key: 'watch',
    title: 'Movies & Web Series',
    icon: Film,
    categories: ['movie', 'series'],
    genreKey: 'movie',
    titleLabel: 'Movies and web series you have watched',
    searchGroup: 'watch',
    searchPlaceholder: 'Search movies & series… try “Stranger Things” or “Av”',
    emptyText: 'Search above and pick the movies and series you have watched — they appear here as posters.',
    creators: { key: 'movie', label: 'Favourite actors, directors or creators', placeholder: 'e.g. Christopher Nolan, Shah Rukh Khan' },
  },
  {
    key: 'book',
    title: 'Books',
    icon: BookOpen,
    categories: ['book'],
    genreKey: 'book',
    titleLabel: 'Books you have read',
    searchGroup: 'book',
    searchPlaceholder: 'Search books… try “Harry Potter” or “Agatha Christie”',
    emptyText: 'Search above and pick books you have read.',
    creators: { key: 'book', label: 'Favourite authors', placeholder: 'e.g. Agatha Christie, Paulo Coelho' },
  },
  {
    key: 'music',
    title: 'Music',
    icon: Music,
    categories: ['music'],
    genreKey: 'music',
    titleLabel: 'Favourite songs',
    searchGroup: 'music',
    searchPlaceholder: 'Search songs or artists… try “Kesariya” or “Coldplay”',
    emptyText: 'Search above and pick songs you love.',
    creators: { key: 'music', label: 'Favourite artists', placeholder: 'e.g. Arijit Singh, Queen' },
    prefs: [
      { key: 'music_mood', label: 'What kind of music do you enjoy most?', options: ['calm', 'energetic', 'romance', 'emotional', 'motivation'] },
    ],
  },
  {
    key: 'anime',
    title: 'Anime & Animation',
    icon: Sparkles,
    categories: ['anime'],
    genreKey: 'anime',
    titleLabel: 'Anime you have watched',
    searchGroup: 'anime',
    searchPlaceholder: 'Search anime… try “Death Note” or “Naruto”',
    emptyText: 'Search above and pick anime you have watched.',
    listPref: { key: 'anime_characters', label: 'Favourite characters', placeholder: 'e.g. Naruto, L, Totoro' },
  },
  {
    key: 'game',
    title: 'Games',
    icon: Gamepad2,
    categories: ['game'],
    genreKey: 'game',
    titleLabel: 'Favourite games',
    searchGroup: 'game',
    searchPlaceholder: 'Search games… try “Minecraft” or “Hollow Knight”',
    emptyText: 'Search above and pick games you enjoy.',
    prefs: [
      { key: 'gaming_style', label: 'What do you enjoy most in games?', options: ['story', 'competitive', 'relaxing', 'exploration', 'multiplayer', 'puzzles'] },
      { key: 'gaming_platform', label: 'Where do you play?', options: ['PC', 'Console', 'Mobile', 'All of them'] },
    ],
  },
  {
    key: 'hobby',
    title: 'Other Hobbies',
    icon: Palette,
    categories: ['hobby'],
    hobby: true,
  },
]

/** Languages offered in preferences (values match the recommender's language mapping). */
export const LANGUAGES = ['English', 'Hindi', 'Tamil', 'Telugu', 'Malayalam', 'Kannada', 'Marathi', 'Bengali', 'Punjabi', 'Japanese', 'Korean', 'Spanish', 'French', 'German']
