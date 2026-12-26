# عقد البيانات: `model/*.json`

الوحدة متر. +x يمين، +y أعلى المخطط، z=0 منسوب الأرض النهائي. الأشكال إما `"rect":[x,y,عرض,عمق]` أو `"poly":[[x,y],…]`. **الغرف ترسم إلى محاور الجدران**، فالغرف المتجاورة تتشارك الحافة نفسها والأداة تخصم السماكة. مثال كامل: `villa-office/projects/_example/model/`.

## site.json
`name, location, lat, lon, tz` · `y_axis_bearing`: اتجاه +y بالدرجات من الشمال مع عقارب الساعة (0 شمال، 90 شرق، 180 جنوب).
`plot`: نقاط الأرض. `edges[i]` هو الضلع من النقطة i إلى i+1: `{name, type: street|neighbour|open, setback, road_width?}`.
`rules`: `max_coverage` و`max_far` (كسور، 0.5)، `max_height` (حتى أعلى الدروة)، `max_floors`، `room_min` اختياري `{"bedroom":[مساحة,عرض,نافذة؟]}`.
`rules` من العميل: `max_total` (مجموع الطوابق + البلاكين العلوية) و`zone: {rect|poly}` نطاق البناء.
`rule_sources`: لكل قاعدة ومعها `setbacks`: `{status: verified|assumed, source}`.
`rules.wet_avoid: ["west"]` جهات ممنوعة للحمامات والغسيل · `rules.client_min: {majlis: {area, width}}` حدود صافية يطلبها العميل · `rules.window_prefer: {side, share}` نسبة الغرف التي يجب أن يكون لها شباك على جهة. `openings[].fixed: true` زجاج لا يُفتح.
`neighbours`: `[{rect|poly, h}]` مباني الجوار في المشهد. `wind`: `[{name, from, good}]` · `views`: `[{name, bearing, good}]`.

## plan.json
`project: {name_ar, name_en}` · `wall: {ext, int}` · `sections: {x, y}` مواقع القطع.
`floors`: `{id, name, z, h, rooms, openings}`، و`h` من أرضية إلى أرضية، و`z` لكل طابق = `z+h` لما تحته. سماكة البلاطة 0.35 من ضمن h.

**غرفة** `{id, name, type, rect|poly, outdoor?, furniture?, label?}`. المعرّف فريد في المشروع كله.
الأنواع: `majlis living dining kitchen bedroom master office maid bath wc dressing laundry store corridor entrance stair lift garage void terrace`.
- `void` فراغ علوي بلا أرضية. `outdoor: true` للشرفات والتراسات (`guard: false` لإلغاء الدرابزين).
- `stair`: الحقل `stair: "u"|"straight"|"spiral"`، و`flip: true` لعكس جهة البداية (البداية عند أصغر إحداثي للبعد الأطول). للحلزوني: `spiral: {c:[x,y], d: القطر الخارجي, inner: نصف القطر الداخلي, start: زاوية البداية من +x عكس الساعة, sweep: زاوية الدوران (سالبة مع الساعة)}`، و`mat` للخامة. فتحة البلاطة تُقص آلياً. طابق الوصول يلزمه `landing: {z, t, poly, guard:{h, lines:[[[x,y],…]]}}`: البسطة والحاجز، وتُفتح عندها الخلية كلها عدا البسطة، وغيابهما خطأ. الغرفة نفسها يجب أن تتطابق في الطوابق، ويمكن أن تكون أكبر من الدرج.
- `garage`: الحقل `ramp` يصف حل فرق المنسوب.

**فتحة** `{id, kind, a, b, sill?, head?}`: قطعة من محور الجدار. الأنواع `door window slide open garage`. القيم الافتراضية للجلسة 0.9 للنافذة و0 لغيرها، والعتبة 2.4 من أرضية الطابق، ويجب أن تقل عن `h-0.2`. `panel` عرض تقسيمة الزجاج. `into` معرّف الغرفة التي يفتح الباب نحوها، و`finish: "frosted"` زجاج مصنفر، و`infill: "louvre"` شرائح تهوية بدل الزجاج.

**أثاث** `{kind, rect, face: down|up|left|right, plan_only?}` (`plan_only: true` يرسمه في المخطط ويخفيه من 3D حين ترسمه الواجهات بتفصيل) و`face` جهة مقدمة القطعة: (الفحص يقيس الممر من باب الحمام إلى كل جهاز: أقل من 0.70م تنبيه، وأقل من 0.55م خطأ) `bed sofa table counter island wardrobe desk hob basin sink wc tub shower rug tv plant car fridge oven washer dryer shaft`.

## structure.json
`system` · `columns`: `{id, x, y, w, d, floors:[…], exposed?, transfer?}` · `beams`: `{from, to, floor, depth, w}` · `cantilevers`: `{floor, length, solution}` حيث floor هو الطابق البارز · `shear_walls`: `{id, rect, dir, floors, t, note?}` جدران قص تُرسم في لوحات الأعمدة، والفتحة التي تقطع جداراً بلا `note` خطأ.

## landscape.json
`water`: `{name, kind: pool|feature, rect|poly, depth}` · `paving`، `lawn`، `beds`: `{name, rect|poly, mat?, label?}`. عند التداخل تفوز الأولوية: ماء، أرضيات، أحواض، عشب.
`species`: `{id, name, latin, form: palm|round, height, canopy, litter: low|medium|high, evergreen, color, why}` · `trees`: `{species, x, y, planter?}`.
`trees[].canopy` يغيّر مقاس شجرة بعينها (حجم النضج، وعليه الفحص والمخططات)، و`trees[].young` تاجها في الرندر فقط لإظهار الأشجار الجديدة في سنواتها الأولى. `context_trees` أشجار خارج الأرض للمشهد فقط. `context_mat` خامة الأرض المحيطة. `focus: [x,y,عرض,عمق]` نافذة الرسومات المكبرة في الأراضي الأطول من 60م.
`boundary`: `{h, mat?, gates:[{name, a, b, h?, mat?}]}`.

## facade.json
`parapet`، `wall_material` · `materials`: `{مفتاح: {name, color, rough, desc}}`. المفاتيح الجاهزة: `wall glass frame wood slab plinth metal stone guard paving lawn bed water boundary column`.
`zones`: `{floor, rect|poly, mat}` أي جدار خارجي داخل الشكل يأخذ الخامة.
`features`: `{id, kind:"box", rect|poly, z0, z1, mat}` · `{kind:"louvres", a, b, z0, z1, spacing, size:[عرض,عمق], mat}` · `{kind:"pergola", rect, z, depth, spacing, dir:"x|y", mat}`. المناسيب هنا مطلقة من z=0.
`cameras`: `{id, name, eye:[x,y,z], target, lens, date:"MM-DD", time: 16.5, mood, interior?, tilt?, exposure?}`.

## حدود الأدوات
الأسقف مستوية، والجدران رأسية مستقيمة (المنحني يقرّب بمضلع). الدرج والأثاث الداخلي مبسطان في النموذج الثلاثي. ظلال الموقع من كتلة الفيلا فقط. الفحوص الإنشائية قواعد أولية وليست حساباً.
