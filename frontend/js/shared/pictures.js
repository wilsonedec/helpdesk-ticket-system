"use strict";

/* Pictures: shrink a picture in the browser before it is sent.
   A phone photo can be 5 MB or more. After shrinking it is usually under 300 KB, so it uploads fast and the
   server (which only accepts up to 2 MB) rarely has to say no. */

const PICTURE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const PICTURE_PICK_LIMIT = 15 * 1024 * 1024;        // the biggest file we try to open
const PICTURE_SEND_LIMIT = 2 * 1024 * 1024;         // the biggest picture the server accepts

/* Returns a JPEG file ready to send. square: crop the middle into a square (for profile photos). */
async function preparePicture(file, { maxSide = 1280, square = false, quality = 0.85 } = {}) {
  if (!PICTURE_TYPES.includes(file.type)) throw new Error("Use a JPG, PNG or WebP picture.");
  if (file.size > PICTURE_PICK_LIMIT) throw new Error("That picture is too big. Choose one under 15 MB.");

  let image;
  try {
    image = await createImageBitmap(file);
  } catch (error) {
    throw new Error("That file could not be opened as a picture.");
  }

  let sx = 0, sy = 0, sw = image.width, sh = image.height, width, height;
  if (square) {
    const side = Math.min(sw, sh);
    sx = (sw - side) / 2; sy = (sh - side) / 2; sw = side; sh = side;
    width = height = Math.min(maxSide, side);
  } else {
    const scale = Math.min(1, maxSide / Math.max(sw, sh));
    width = Math.max(1, Math.round(sw * scale));
    height = Math.max(1, Math.round(sh * scale));
  }

  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  context.fillStyle = "#ffffff";                    // a PNG with see-through parts gets a white background
  context.fillRect(0, 0, width, height);
  context.drawImage(image, sx, sy, sw, sh, 0, 0, width, height);
  if (image.close) image.close();

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
  if (!blob) throw new Error("That picture could not be prepared. Try another one.");
  if (blob.size > PICTURE_SEND_LIMIT) throw new Error("That picture is still too big. Try a smaller one.");
  return blob;
}

/* The form the server expects for an upload. */
function pictureForm(blob) {
  const form = new FormData();
  form.append("file", blob, "picture.jpg");
  return form;
}
