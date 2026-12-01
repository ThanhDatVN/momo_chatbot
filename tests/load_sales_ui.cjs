"use strict";
// Follow the page's script order, so DOM checks exercise the same modules as the browser.
module.exports = async function loadSalesUI(window, base) {
  if(!window.crypto.subtle)Object.defineProperty(window.crypto,'subtle',{value:require('node:crypto').webcrypto.subtle});
  if(!window.TextEncoder)window.TextEncoder=require('node:util').TextEncoder;
  const sources = [];
  for (const script of window.document.querySelectorAll('script[src^="/assets/"]')) {
    const response = await fetch(new URL(script.getAttribute("src"), base));
    if (!response.ok) throw Error("Script unavailable: " + script.src);
    sources.push(await response.text());
  }
  window.eval(sources.join("\n"));
};
