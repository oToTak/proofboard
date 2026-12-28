"use strict";
// Найкоротше підключення: дані з файла, дві дії в картці; нічого не зберігається.
fetch("board.json").then(answer => answer.json()).then(board => {
  const set = (card, status) => {
    const cards = board.cards.map(c => c.id === card.id ? {...c, status} : c);
    board = {...board, cards};
    Board.update(board);
  };
  Board.start(document.body, board, {
    actions: card => card.status === "done" ? [{text: "Повернути", run: () => set(card, "now")}] : [{text: "Зроблено", run: () => set(card, "done")}],
  });
});
