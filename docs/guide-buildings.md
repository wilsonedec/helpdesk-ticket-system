# Guide: editing the building list

The list of buildings in the **New ticket** and **Add faculty** forms comes from a text file called `buildings.txt`.
Write one building on each line. The first list holds the offices of CMDI.

## On PythonAnywhere (the live site)

1. Log in to pythonanywhere.com.
2. Open the **Files** tab, then the folder `helpdesk_data`.
3. Click `buildings.txt`. It opens in the editor.
4. Add, change or delete lines. One building on each line.
5. Press **Save**, then refresh the page of your site (F5). You do not need to press Reload.

## On your own computer

Open `database\buildings.txt` in Notepad, edit it, save it, and refresh the browser.

## What the list holds at the start

```
# A line that starts with # is not read
Auditorium
Library
Comlab
Finance
OSAS
Registrar
Clinic
Activity area
Guidance
DEAN Office
Court room
NSTP Room
Tourism Lab
```

## If the live site still shows an old list

If you never edited `buildings.txt`, the system replaces it with the new CMDI list the first time a new version opens.
If you did edit it before, the system leaves your file alone. In that case, delete `buildings.txt` (in `helpdesk_data`), refresh the site,
and the system makes it again from the list above. Or copy the list above into the file.

## Good to know

- One building on each line. Do not use commas.
- Blank lines and lines that start with `#` are not read.
- If you remove a building from the list, tickets that already use it keep it.
- A new zip never overwrites this file once you have edited it, so your changes are safe when you update.
