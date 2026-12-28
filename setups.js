/*
 * Wurm Max Speed Calculator - setups as short text, for links and for the saved slots.
 * Copyright (C) 2026 wurmaper, GNU AGPL v3.0, see LICENSE.
 *
 * setup: { vehicle, rarity, rune, animals: [{ name, traits: {key: true}, shoes: [{ ql, enchant, rarity }] }] }
 * text:  1~wagon_3_2~hellhorse_csm_98-104-2x4~bison_0
 *        version ~ vehicle_rarity_rune ~ animal_traits_shoe_shoe...   "x4" = four the same in a row
 * Links and saved slots out there use the ids below: add new ones freely, never change the old ones.
 */
'use strict';

var Setups = (function () {
    var C = Calculator;
    var STORAGE_KEY = 'wurm-max-speed-calculator.setups';
    var FIRST_SLOTS = 3;
    var VEHICLE_IDS = { cart: 'Large Cart', wagon: 'Wagon', transporter: 'Ship/Creature Transporter', chariot: 'Sturdy Chariot' };
    var TRAIT_IDS = { c: 'color', s: 'stronger', l: 'strong_legs_new', b: 'strong_body', m: 'carry_more' };

    function animalId(name) { return name.toLowerCase().replace(/[^a-z]/g, ''); }

    function has(object, key) { return Object.prototype.hasOwnProperty.call(object, key); }

    function encode(setup) {
        var vehicle = Object.keys(VEHICLE_IDS).filter(function (id) { return VEHICLE_IDS[id] === setup.vehicle.name; })[0];
        return ['1', [vehicle, setup.rarity, setup.rune].join('_')].concat(setup.animals.map(function (a) {
            var traits = Object.keys(TRAIT_IDS).filter(function (id) { return a.traits[TRAIT_IDS[id]]; }).join('') || '0';
            var shoes = [];
            if (C.byName(C.ANIMALS, a.name).shoes) {
                a.shoes.forEach(function (s) {
                    var text = [+s.ql.toFixed(4), s.enchant, s.rarity].join('-'), last = shoes[shoes.length - 1];
                    if (last && last.text === text) { last.count++; } else { shoes.push({ text: text, count: 1 }); }
                });
            }
            return [animalId(a.name), traits].concat(shoes.map(function (s) {
                return s.text + (s.count > 1 ? 'x' + s.count : '');
            })).join('_');
        })).join('~');
    }

    // Returns null for anything that is not a valid setup: the text may come from anywhere.
    function decode(text) {
        var parts = String(text).split('~');
        var head = /^([a-z]+)_([0-3])_([0-3])$/.exec(parts[1] || '');
        if (parts[0] !== '1' || !head || !has(VEHICLE_IDS, head[1])) { return null; }
        var vehicle = C.byName(C.VEHICLES, VEHICLE_IDS[head[1]]);
        var animals = parts.slice(2).map(function (part) {
            var fields = part.split('_');
            var animal = C.ANIMALS.filter(function (a) { return animalId(a.name) === fields[0]; })[0];
            if (!animal || !/^(0|[cslbm]+)$/.test(fields[1] || '')) { return null; }
            var traits = {}, shoes = [], valid = true;
            Object.keys(TRAIT_IDS).forEach(function (id) { if (fields[1].indexOf(id) >= 0) { traits[TRAIT_IDS[id]] = true; } });
            fields.slice(2).forEach(function (field) {
                var m = /^(\d{1,3}(?:\.\d{1,4})?)-(\d{1,3})-([0-3])(?:x([2-4]))?$/.exec(field);
                if (!m) { valid = false; return; }
                for (var i = 0; i < +(m[4] || 1); i++) { shoes.push({ ql: C.parseQl(m[1]), enchant: C.parseEnchant(m[2]), rarity: +m[3] }); }
            });
            return valid && shoes.length <= (animal.shoes ? 4 : 0) ? { name: animal.name, traits: traits, shoes: shoes } : null;
        });
        if (animals.length > vehicle.max || animals.indexOf(null) >= 0) { return null; }
        return { vehicle: vehicle, rarity: +head[2], rune: +head[3], animals: animals };
    }

    // "Wagon, 2x Hell Horse + 2x Bison"
    function describe(setup) {
        var counts = {};
        setup.animals.forEach(function (a) { counts[a.name] = (counts[a.name] || 0) + 1; });
        var animals = Object.keys(counts).map(function (n) { return (counts[n] > 1 ? counts[n] + 'x ' : '') + n; });
        return setup.vehicle.name + (animals.length ? ', ' + animals.join(' + ') : '');
    }

    // Slots: an array of null or { name, setup }, where an empty name means "use describe()".
    function read() {
        var slots = [];
        try {
            var data = JSON.parse(localStorage.getItem(STORAGE_KEY));
            if (Array.isArray(data)) {
                slots = data.map(function (s) {
                    return s && decode(s.setup) ? { name: String(s.name || ''), setup: String(s.setup) } : null;
                });
            }
        } catch (e) { /* no storage, or not ours: start empty */ }
        while (slots.length < FIRST_SLOTS) { slots.push(null); }
        return slots;
    }

    // Reads again before writing, so that two open tabs do not undo each other. False if the browser refuses.
    function change(edit) {
        var slots = read();
        edit(slots);
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(slots)); return true; } catch (e) { return false; }
    }

    return { STORAGE_KEY: STORAGE_KEY, encode: encode, decode: decode, describe: describe, read: read, change: change };
})();
