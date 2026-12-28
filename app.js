/*
 * Wurm Max Speed Calculator - the page. The formula is in calculator.js.
 * Copyright (C) 2026 wurmaper, GNU AGPL v3.0, see LICENSE.
 */
'use strict';

(function () {
    var C = Calculator;
    var $ = function (id) { return document.getElementById(id); };

    function el(tag, props, children) {
        var node = Object.assign(document.createElement(tag), props || {});
        (children || []).forEach(function (c) { node.append(c); });
        return node;
    }

    function select(labels) {
        return el('select', {}, labels.map(function (text, i) { return el('option', { value: i, textContent: text }); }));
    }

    function names(list) { return list.map(function (x) { return x.name; }); }

    // ---- Animal slots ----

    function numberField(label, max, parse, format) {
        var input = el('input', { type: 'text', inputMode: 'decimal', value: format(0) });
        input.setAttribute('aria-label', label);
        input.addEventListener('focus', function () { input.select(); });
        input.addEventListener('blur', function () { input.value = format(parse(input.value)); });
        function step(delta) {
            input.value = format(Math.min(max, Math.max(0, parse(input.value) + delta)));
            update();
        }
        // Only while the field is focused, so that scrolling the page never changes a value.
        input.addEventListener('wheel', function (e) {
            if (document.activeElement === input && e.deltaY) { e.preventDefault(); step(e.deltaY < 0 ? 1 : -1); }
        }, { passive: false });
        input.addEventListener('keydown', function (e) {
            if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); step(e.key === 'ArrowUp' ? 1 : -1); }
        });
        return input;
    }

    function createSlot(index) {
        var slot = { traits: {}, shoes: [] };
        slot.enabled = el('input', { type: 'checkbox', checked: index === 0 });
        slot.type = select(names(C.ANIMALS));
        slot.type.setAttribute('aria-label', 'Animal ' + (index + 1) + ' type');

        // Traits without effect go last, each on a row of its own.
        var live = C.TRAITS.filter(function (t) { return t.bonus !== 0; });
        var dead = C.TRAITS.filter(function (t) { return t.bonus === 0; });
        var traits = el('div', { className: 'traits' }, live.concat(dead).map(function (t) {
            var box = slot.traits[t.key] = el('input', { type: 'checkbox', disabled: t.bonus === 0 });
            var label = el('label', {}, [box, ' ' + t.name]);
            var notes = [];
            if (t.rare) { notes.push('rare'); }
            if (t.bonus === 0) { notes.push('no effect on max speed'); label.className = 'dead'; }
            if (t.extra) { notes.push(t.extra); }
            if (notes.length) { label.append(' ', el('small', { textContent: '(' + notes.join(', ') + ')' })); }
            return label;
        }));

        slot.shoesTitle = el('div');
        var body = el('tbody', {}, [0, 1, 2, 3].map(function (i) {
            var name = 'Animal ' + (index + 1) + ' shoe ' + (i + 1) + ' ';
            var shoe = {
                ql: numberField(name + 'QL', C.MAX_QL, C.parseQl, C.formatQl),
                enchant: numberField(name + 'WoA or BotD', C.MAX_ENCHANT, C.parseEnchant, String),
                rarity: select(C.RARITIES)
            };
            shoe.rarity.setAttribute('aria-label', name + 'rarity');
            slot.shoes.push(shoe);
            return el('tr', {}, [shoe.ql, shoe.enchant, shoe.rarity].map(function (f) { return el('td', {}, [f]); }));
        }));
        slot.table = el('table', { className: 'shoes' }, [
            el('thead', {}, [el('tr', {}, ['QL', 'WoA / BotD', 'Rarity'].map(function (t) { return el('th', { textContent: t }); }))]),
            body
        ]);
        slot.box = el('fieldset', {}, [
            el('legend', {}, [el('label', {}, [slot.enabled, ' Animal ' + (index + 1)])]),
            slot.type, traits, slot.shoesTitle, slot.table
        ]);
        return slot;
    }

    function readSlot(slot) {
        var traits = {};
        C.TRAITS.forEach(function (t) { traits[t.key] = slot.traits[t.key].checked; });
        return {
            name: C.ANIMALS[slot.type.value].name,
            traits: traits,
            shoes: slot.shoes.map(function (s) {
                return { ql: C.parseQl(s.ql.value), enchant: C.parseEnchant(s.enchant.value), rarity: +s.rarity.value };
            }).filter(function (s) { return s.ql > 0 || s.enchant > 0 || s.rarity > 0; })   // an empty row is no shoe
        };
    }

    // Hide places the vehicle does not have, grey out shoes the animal cannot wear.
    function refreshSlot(slot, available) {
        var animal = C.ANIMALS[slot.type.value];
        if (!available) { slot.enabled.checked = false; }
        slot.box.hidden = !available;
        slot.box.classList.toggle('off', !slot.enabled.checked);
        slot.table.classList.toggle('off', slot.enabled.checked && !animal.shoes);
        slot.shoesTitle.textContent = !animal.shoes ? 'Horseshoes: this animal cannot wear them'
            : animal.name === 'Unicorn' ? 'Horseshoes (gold, silver, electrum or empyrean)' : 'Horseshoes';
        slot.shoes.forEach(function (s) { s.ql.disabled = s.enchant.disabled = s.rarity.disabled = !animal.shoes; });
    }

    // ---- Result ----

    // Everything besides horseshoe QL and enchant that is not at its best yet.
    function improvements(vehicle, animals) {
        var shod = animals.filter(function (a) { return C.byName(C.ANIMALS, a.name).shoes; });
        var strongest = Math.max.apply(null, C.ANIMALS.filter(function (a) { return a.shoes; }).map(function (a) { return a.strength; }));
        return [
            [+$('rune').value < C.RUNES.length - 1, 'a better rune'],
            [+$('rarity').value < C.RARITIES.length - 1, 'a rarer vehicle'],
            [shod.some(function (a) {
                return a.shoes.length < 4 || a.shoes.some(function (s) { return s.rarity < C.RARITIES.length - 1; });
            }), 'rarer horseshoes'],
            [animals.length < vehicle.max, 'more animals'],
            [shod.length < animals.length, 'animals that can wear horseshoes'],
            [shod.some(function (a) { return C.byName(C.ANIMALS, a.name).strength < strongest; }), 'stronger animals'],
            [animals.some(function (a) {
                return C.TRAITS.some(function (t) { return t.bonus > 0 && !a.traits[t.key]; });
            }), 'more traits']
        ].filter(function (x) { return x[0]; }).map(function (x) { return x[1]; });
    }

    function update() {
        var vehicle = C.VEHICLES[$('vehicle').value];
        slots.forEach(function (s, i) { refreshSlot(s, i < vehicle.max); });
        var animals = slots.filter(function (s) { return s.enabled.checked; }).map(readSlot);
        var hitched = 'Animals: ' + animals.length + '/' + vehicle.max;

        if (animals.length < vehicle.min) {
            $('speed').textContent = '0.00 km/h';
            $('details').textContent = hitched;
            $('next').textContent = 'This vehicle needs at least ' + vehicle.min + (vehicle.min === 1 ? ' animal.' : ' animals.');
            return;
        }

        function speedAt(offset) {
            return C.maxSpeed(vehicle, animals, +$('rarity').value, C.RUNES[$('rune').value][1], offset);
        }
        // Enchant power is shown rounded down in game. When the hidden part can change the
        // speed, give both ends and the expected case (+0.5 per enchanted shoe).
        var low = speedAt(0), high = speedAt(0.999999), expected = speedAt(0.5);
        if (high.kmh !== low.kmh) {
            $('speed').textContent = low.kmh.toFixed(2) + ' – ' + high.kmh.toFixed(2) + ' km/h';
            $('speed').append(el('small', { textContent: 'most likely ' + expected.kmh.toFixed(2) + ' km/h' }));
            $('details').textContent = 'Raw: ' + low.raw.toFixed(2) + ' – ' + high.raw.toFixed(2) + ' | Steps: ' + low.steps +
                (high.steps - low.steps > 1 ? ' to ' : ' or ') + high.steps + ' | ' + hitched +
                '. A range, because the game shows enchant power rounded down.';
        } else {
            $('speed').textContent = low.kmh.toFixed(2) + ' km/h';
            $('details').textContent = 'Raw: ' + low.raw.toFixed(2) + ' | Steps: ' + low.steps +
                (low.steps > C.CLIENT_MAX_STEPS ? ' (client cap ' + C.CLIENT_MAX_STEPS + ')' : '') + ' | ' + hitched;
        }

        var text = '';
        if (low.steps >= C.CLIENT_MAX_STEPS) {
            text = 'Maximum speed: the client allows no more than ' + (C.CLIENT_MAX_STEPS * C.KMH_PER_STEP).toFixed(2) + ' km/h.';
        } else {
            var next = C.nextStep(vehicle, animals, low, C.RUNES[$('rune').value][1]);
            var points = next && Math.ceil(next.points - 1e-9);
            if (next && next.points <= next.room) {
                text = 'Next step: add ' + points + ' points of QL or enchant in total, over all shoes.';
            } else if (next) {
                var better = improvements(vehicle, animals);
                text = better.length ? 'Next step: QL and enchant alone are not enough (' + points + ' more points needed, ' +
                    Math.floor(next.room) + ' left to gain). What can still help: ' + better.join(', ') + '.'
                    : 'Top speed for this vehicle: nothing left to improve would give another step.';
            }
        }
        $('next').textContent = text;
    }

    // ---- Formulas, built from the values the calculator uses ----

    function table(header, rows) {
        return el('table', {}, [
            el('thead', {}, [el('tr', {}, header.map(function (h) { return el('th', { textContent: h }); }))]),
            el('tbody', {}, rows.map(function (r) { return el('tr', {}, r.map(function (c) { return el('td', { textContent: c }); })); }))
        ]);
    }

    function fillFormulas() {
        var cap = C.CLIENT_MAX_STEPS;
        function section(title, content) {
            $('formulas').append(el('h3', { textContent: title }), typeof content === 'string' ? el('pre', { textContent: content }) : content);
        }
        section('Speed',
            'Raw   = (10 x FinalStrength x VehicleBase + BisonBonus) x (1 + Rune)\n' +
            'Steps = Raw rounded down, at most 127\n' +
            'km/h  = Steps x 0.72, counting at most ' + cap + ' steps (' + (cap * C.KMH_PER_STEP).toFixed(2) + ' km/h, client limit)\n\n' +
            'Rune       = 0.05, 0.075 or 0.10\n' +
            'BisonBonus = number of bison x VehicleBase (wagon only)');
        section('Pulling strength',
            'FinalStrength = VehicleRarity x 0.1 + sum over animals of\n' +
            '                AnimalStrength / (HitchSlots x 10) x MountSpeedMod\n\n' +
            'HitchSlots is the number of places on the vehicle, not of animals hitched.\n' +
            'Rarity: none 0, rare 1, supreme 2, fantastic 3.');
        section('MountSpeedMod (per animal)',
            'MountSpeedMod = 0.9 + traits + horseshoes\n\n' +
            '0.9 is a well fed, healthy animal, which this calculator assumes.\n' +
            'Each horseshoe = max(10, QL) / 2000 + WoA or BotD / 2000 + rarity x 0.03');
        section('Vehicles', table(['Vehicle', 'Base', 'Hitch slots', 'Min. animals'],
            C.VEHICLES.map(function (v) { return [v.name, v.base.toFixed(3), v.max, v.min]; })));
        section('Animals', table(['Animal', 'Strength', 'Horseshoes', 'Note'],
            C.ANIMALS.map(function (a) { return [a.name, a.strength, a.shoes ? 'yes' : 'no', a.note || '']; })));
        section('Traits', table(['Trait', 'Bonus', 'Note'],
            C.TRAITS.map(function (t) { return [t.name, t.bonus ? '+' + t.bonus : '0', t.note || '']; })));
    }

    [['vehicle', names(C.VEHICLES)], ['rarity', C.RARITIES], ['rune', C.RUNES.map(function (r) { return r[0]; })]].forEach(function (f) {
        $(f[0]).append.apply($(f[0]), Array.from(select(f[1]).children));
        $(f[0]).value = 0;      // moving the options over leaves the last one selected
    });
    var slots = [0, 1, 2, 3].map(createSlot);
    slots.forEach(function (s) { $('animals').append(s.box); });
    fillFormulas();
    document.addEventListener('input', update);
    document.addEventListener('change', update);
    update();
})();
