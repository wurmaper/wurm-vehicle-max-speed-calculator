/*
 * Wurm Max Speed Calculator - the formula, ported from vehicle_calculator.py 1.2.0.
 * Keep the order of operations the same as there: a result sitting exactly on a step
 * boundary depends on it.
 *
 * Copyright (C) 2026 wurmaper
 * Licensed under the GNU Affero General Public License v3.0, see LICENSE.
 */
'use strict';

var Calculator = (function () {
    var MAX_QL = 100;
    var MAX_ENCHANT = 110;        // 100 max cast + 5 benediction + 5 from improving
    var CLIENT_MAX_STEPS = 78;    // the client clamps movement to 0.65 m/tick = 56.16 km/h
    var KMH_PER_STEP = 0.72;
    var RARITIES = ['None', 'Rare', 'Supreme', 'Fantastic'];
    var RUNES = [['None', 0], ['5%', 0.05], ['7.5%', 0.075], ['10%', 0.10]];

    var VEHICLES = [
        { name: 'Large Cart', base: 0.75, max: 2, min: 1 },
        { name: 'Wagon', base: 0.70, max: 4, min: 2, bisonBonus: true },
        { name: 'Ship/Creature Transporter', base: 0.50, max: 2, min: 1 },
        { name: 'Sturdy Chariot', base: 0.825, max: 1, min: 1 }
    ];

    var ANIMALS = [
        { name: 'Horse', strength: 25, shoes: true },
        { name: 'Bison', strength: 25, note: 'extra bonus on wagons' },
        { name: 'Hell Horse', strength: 35, shoes: true },
        { name: 'Troll', strength: 40, note: 'to verify: value from WU' },
        { name: 'Crocodile', strength: 35, note: 'to verify: value from WU' },
        { name: 'Unicorn', strength: 30, shoes: true, note: 'gold, silver, electrum or empyrean shoes only' },
        { name: 'Brown Bear', strength: 30 },
        { name: 'Black Bear', strength: 26 },
        { name: 'Cow', strength: 20 },
        { name: 'Bull', strength: 25 },
        { name: 'Donkey', strength: 25, shoes: true, note: 'measured in game' },
        { name: 'Mule', strength: 30, shoes: true, note: 'measured in game' }
    ];

    // Added to MountSpeedMod in this order.
    var TRAITS = [
        { key: 'color', name: 'Ebony black / Molten', bonus: 0.025, note: 'colour' },
        { key: 'stronger', name: 'Stronger than normal', bonus: 0.2, rare: true, note: 'rare trait' },
        { key: 'nimble', name: 'More nimble', bonus: 0, rare: true, extra: 'slope limit 40 → 43 if all have it', note: 'rare; slope limit 40 → 43 if every animal has it' },
        { key: 'strong_legs_new', name: 'Strong legs', bonus: 0.15 },
        { key: 'strong_body', name: 'Strong body', bonus: 0.15 },
        { key: 'carry_more', name: 'Carry more', bonus: 0.25, note: 'the strongest Draft trait' },
        { key: 'easy_on_gear', name: 'Easy on gear', bonus: 0, note: 'no effect on max speed' }
    ];

    function byName(list, name) {
        return list.filter(function (x) { return x.name === name; })[0];
    }

    function parseNumber(text) {
        var t = String(text).trim().replace(',', '.');
        return /^[+-]?(\d+\.?\d*|\.\d+)$/.test(t) ? parseFloat(t) : 0;
    }

    // QL: up to four decimals when Alt is held in game.
    function parseQl(text) { return Math.min(MAX_QL, Math.max(0, parseNumber(text))); }

    // The game shows enchant power as a whole number only.
    function parseEnchant(text) { return Math.min(MAX_ENCHANT, Math.max(0, Math.trunc(parseNumber(text)))); }

    function formatQl(value) {
        var parts = value.toFixed(4).split('.');
        return parts[0] + '.' + parts[1].replace(/0{1,2}$/, '');
    }

    // animal: { name, traits: {key: true}, shoes: [{ ql, enchant, rarity }] }
    function mountSpeedMod(animal, enchantOffset) {
        var mod = 0.9;      // well fed and healthy
        TRAITS.forEach(function (t) {
            if (animal.traits[t.key]) { mod += t.bonus; }
        });
        if (byName(ANIMALS, animal.name).shoes && animal.shoes.length) {
            var total = 0;
            animal.shoes.forEach(function (shoe) {
                // Power is shown rounded down, so the real one is in [shown, shown + 1).
                var power = shoe.enchant > 0 ? Math.min(MAX_ENCHANT, shoe.enchant + enchantOffset) : shoe.enchant;
                total += Math.max(10, shoe.ql) / 2000 + shoe.rarity * 0.03 + power / 2000;
            });
            mod += total;
        }
        return mod;
    }

    function maxSpeed(vehicle, animals, rarity, rune, enchantOffset) {
        if (animals.length < vehicle.min) { return { raw: 0, steps: 0, kmh: 0 }; }
        animals = animals.slice(0, vehicle.max);
        var sum = 0, bison = 0, divisor = vehicle.max * 10;
        animals.forEach(function (a) {
            sum += byName(ANIMALS, a.name).strength / divisor * mountSpeedMod(a, enchantOffset || 0);
            if (a.name === 'Bison') { bison++; }
        });
        var speed = 10 * (rarity * 0.1 + sum) * vehicle.base + (vehicle.bisonBonus ? bison * vehicle.base : 0);
        var raw = speed * (1 + rune);
        var steps = Math.min(127, Math.trunc(raw));     // the server sends the steps as one byte
        return { raw: raw, steps: steps, kmh: Math.min(CLIENT_MAX_STEPS, steps) * KMH_PER_STEP };
    }

    // Points of QL or enchant, spread over the shoes, that are missing to the next step.
    function nextStep(vehicle, animals, result, rune) {
        var shod = animals.filter(function (a) { return byName(ANIMALS, a.name).shoes; });
        if (!shod.length) { return null; }
        var perPoint = 0, current = 0;
        shod.forEach(function (a) {
            perPoint += byName(ANIMALS, a.name).strength / (vehicle.max * 10) * (1 / 2000) * 10 * vehicle.base * (1 + rune);
            a.shoes.forEach(function (s) { current += s.ql + s.enchant; });
        });
        return {
            points: (result.steps + 1 - result.raw) / (perPoint / shod.length),
            room: shod.length * 4 * (MAX_QL + MAX_ENCHANT) - current
        };
    }

    return {
        MAX_QL: MAX_QL, MAX_ENCHANT: MAX_ENCHANT, CLIENT_MAX_STEPS: CLIENT_MAX_STEPS, KMH_PER_STEP: KMH_PER_STEP,
        RARITIES: RARITIES, RUNES: RUNES, VEHICLES: VEHICLES, ANIMALS: ANIMALS, TRAITS: TRAITS,
        byName: byName, parseQl: parseQl, parseEnchant: parseEnchant, formatQl: formatQl,
        maxSpeed: maxSpeed, nextStep: nextStep
    };
})();
