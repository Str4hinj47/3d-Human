// The people, moves and faces shown in the menus. `file` is a .person file in public/people,
// `dye` colours white clothes, `clip` is the name of a clip inside it (see tools/clips.json).
export const PEOPLE = [
  { file: 'taro', label: 'Taro' },
  { file: 'ada', label: 'Ada' },
  { file: 'bruce', label: 'Bruce' },
  { file: 'bo', label: 'Bo', dye: { shirt: '#4d6478', short: '#2c2e33' } },
];

// `mouth` moves the lips with made-up syllables; `face` is worn for the length of the move.
export const MOVES = [
  { clip: 'wave', label: 'Wave', face: 'happy' },
  { clip: 'talk', label: 'Talk', mouth: true },
  { clip: 'laugh', label: 'Laugh', face: 'happy' },
  { clip: 'clap', label: 'Clap', face: 'happy' },
  { clip: 'cheer', label: 'Cheer', face: 'happy' },
  { clip: 'dance', label: 'Dance' },
  { clip: 'silly', label: 'Silly dance', face: 'happy' },
  { clip: 'angry', label: 'Argue', face: 'angry', mouth: true },
];

export const FACES = [
  { name: 'neutral', label: 'Neutral' },
  { name: 'happy', label: 'Happy' },
  { name: 'sad', label: 'Sad' },
  { name: 'angry', label: 'Angry' },
  { name: 'surprised', label: 'Surprised' },
  { name: 'afraid', label: 'Afraid' },
  { name: 'disgusted', label: 'Disgusted' },
];
