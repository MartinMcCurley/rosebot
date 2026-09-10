This folder is OPTIONAL. You almost certainly do not need it.

Rose-bot reads player names directly from the game's memory - all 124,000 of
them, in under three seconds, with no export step. First name, surname and
FM's display name ("Vinícius Júnior" rather than "Vinícius José Paixão de
Oliveira Júnior") all come straight from the player record.

The folder exists only as an override. If you ever want Rose-bot to show a
different name for a player than the one the game holds, drop a file here with
a uid column and a name column and press "Reload names" - anything matched here
wins over what memory says.

  .html .htm   FM's Web Page export (FM menu > Print Screen)
  .rtf .txt    FM's text export
  .csv         any file with a uid column and a name column

folders.txt lists extra folders to check, one path per line.
_names.json is the merged cache. Delete it to start clean.
