# Forja 93 · arte e animação

Esta vinheta em primeira pessoa é uma criação original para o visor circular do SL Studio. A referência é a linguagem dos jogos de tiro para DOS. O vídeo não contém imagens, mapas, personagens, áudio ou código extraídos de jogos. As seis pranchas originais abaixo foram produzidas com o gerador integrado do Codex (`image_gen.imagegen`). Os prompts usados estão transcritos na íntegra.

## Como foi feita

O [renderizador](Raster.cs) desenha geometria texturizada, sombras, iluminação e sprites com teste de profundidade. [A fundição](Cenario.cs) e [o templo](Templo.cs) formam um caminho em três dimensões. A câmera [percorre o trajeto](Caminho.cs) e [acompanha os alvos](Combate.cs). Os modelos das [armas](Armas.cs), as partículas e os [efeitos dos disparos](Efeitos.cs) são desenhados por código. O [painel](Mostrador.cs) reage ao que acontece em cada quadro. O programa [Filme.cs](Filme.cs) organiza os quadros. O SL Studio reproduz o MP4 pronto sem rodar esse renderizador.

## [carcereiro](arte/carcereiro.png)

Fundo transparente.

Production 2D GAME SPRITE SHEET. Exactly TWELVE isolated full-body sprites of ONE SAME original enemy for a 1990s 2.5D PC first-person shooter, TRUE TRANSPARENT background. Wide landscape canvas 4 COLUMNS x 3 ROWS equally spaced evenly aligned, no borders. Each sprite must fit in its cell with generous clear margin and completely separate silhouettes. Player sees it running STRAIGHT AT the camera in first person, full frontal view, no ground or shadows. High end hand-pixeled, digitized painted maquette look, gritty shading with chunky pixels, deep contrasting shadows and dark outer edges. Use rich limited DOS pixel palette, no smooth cartoon. Original monster called a Kiln Warden: a bulky demonic red-orange skinned humanoid bruiser with a broad ivory jaw, two short white tusks growing up, glowing acid yellow eyes under heavy brow, black mohawk of small bone spikes, huge muscular bare crimson shoulders, rusty steel riveted cuffs, five claw fingers, torn dark waist cloth at hips, strong digitigrade claw feet. No weapons. Very distinct face and silhouette. Keep horn positions, details and coloration consistent throughout.
ROW 1: four consecutive alternating walking/running poses STRAIGHT AT THE VIEWER. Left leg forward, passing pose, right leg forward, passing pose, fists swing opposing legs. ROW 2: 1 raising right fist to cast fire, 2 powerful lunge throwing claw at camera, 3 arms thrown apart pained recoiling head tilted back, 4 struck doubling over clutching chest. ROW 3: death animation in four progressive phases, 1 stumbling backward flung arms, 2 dropping to knees, 3 falling sideways on ground, 4 completely collapsed dead horizontal body on its side face to the ground. Keep each ONE sprite in a SINGLE grid box. Visible head to toes for ALL. No text, no numbers, no annotations, no tiles or grid, no action trails, no background. Invent new design, do not depict an existing character or reproduce any existing game assets.

## [mastim](arte/mastim.png)

Fundo transparente.

Game animation contact sheet, pure transparent background, EXACTLY twelve single sprites total, regular 4 columns by 3 rows. Each cell has ONE separate sprite of the same original hellhound beast for a retro 1990s horror PC 2.5D first-person dungeon shooter, as seen from the player's first-person point of view. High-quality nostalgic pixel art, hand-detailed digitized clay model translated to pixel art with visible clusters of pixel highlights and dark outer edges, limited palette with strong contrast for readability at 70 pixels high. This original quadruped beast is a feral ash-grey armored hyena with broad high muscular mountainous back, two rows of cream bone jagged dorsal spines, two orange glowing eyes and a huge VERY bright orange split lion jaw wide open full of long white fangs, powerful long gorilla-like front legs, black steel collars with one glowing turquoise round lens over its throat. Nothing else. It has NO wings, NO rider, NO horns. Threatening, not cute. No existing game character. Same details in ALL twelve sprites. EXACT EVEN GRID layout with wide transparent gutter, each sprite fully inside its own box, no ground shadow, no guides or letters or numbers.
ROW ONE: four distinct running animation poses TOWARD CAMERA, straight frontal, broad low predatory quadruped. Stagger each foot action. ROW TWO: first crouched low head down and eyes up preparing to pounce; second wide toothy mouth open jumping directly at camera feet extended; third hit on the right, head twisted aside and snarling in pain; fourth flinching from an impact. ROW THREE: four poses showing progressive FALL, with the creature 1 rearing back, 2 falling to its side, 3 slumping sideways, 4 lying dead flat horizontal curled up on the floor jaws agape on its side. All must be separate, no effects, no ground or shadow, wide canvas. No mockup.

## [regente](arte/regente.png)

Fundo transparente.

TRANSPARENT background sprite atlas of ONE huge original final boss for a retro 1990s PC dark fantasy science fiction first-person shooter. Detailed identically sized sprites in a strict invisible grid of 4 columns × 3 rows = 12 poses. Detailed traditional pixel art sprite look as if digitized from a hand-sculpted figure, deep occlusion, rich DOS palette, sharp clusters of bright and dark pixels, vividly glossy highlights, near-black outline for definition. No anime, no cute cartoon, no chibi. Design a massive dreadnought called the Brass Abbot, a giant hulking faceless gothic armored executioner wreathed in a heavy tattered purple ceremonial tabard. His head is an angular BLACK IRON BELL HELMET with a thin horizontal glowing cyan eye slit, long, upwards curved GOLDEN wing-shaped flanges on the helmet. His massive shoulders have aged yellow brass cathedral armor plating, his chest holds a single luminous cyan furnace core within gold ribs, his left arm ends in a large metal nozzle, his other hand clenches a giant spiked bronze gauntlet. Thick articulated legs and boots. No human face. Striking big readable yellow broad silhouette against dark hallways. Invent your own unique design, no existing game assets.
ROW 1 EXACT four consecutive walk poses stepping straight TOWARD THE VIEWER, front on, left forward, passing, right forward, passing. ROW 2: 1 frontal charging weapon, 2 aiming his wide arm cannon toward viewer in firing stance, 3 taking damage reeling back arms wide, 4 weakened and slumped head down. ROW 3 is destruction sequence of same character in 4 distinct frames: 1 arms splayed and glowing core cracking, 2 falling to knees, 3 falling onto the floor tilted sideways, 4 finally a low heap of broken golden armor collapsed flat on ground. Full body within each cell, no cut off, each cell has ONE sprite only. Strictly 12 sprites, all separate with a generous gutter of empty transparent space, no scenery, NO grid lines, no captions or numbers or text, no floating particles, no ground shadow. Wide canvas.

## [ceus](arte/ceus.png)

Fundo opaco.

A seamless panoramic scrolling skybox landscape texture for a 1990s PC sci fi horror FPS animation, equirectangular horizon, WIDE 3:2 landscape image. Original old-school pixel art, detailed hand-painted 256 color DOS palette, well defined pixel clusters, dramatic strong-value silhouettes, nostalgic 1994 gritty videogame look. Looking out from a blasted planet at hellfire orange sunset: very dark burnt umber mountain cliffs and jagged basalt peaks silhouetted against the wild orange-red glowing cloud banks with golden seams of light, a large cracked pale amber full moon near the left third of the frame half obscured by orange clouds. The horizon line should be 75% of the way down the image; tallest cliffs rise to just above halfway up frame. Richly textured red and maroon sky upper part, middle bright orange, dark mountains below. Tiny distant volcano plumes and red lava lines down the far slopes. Continuous across left/right edges. No buildings, no foreground cliffs above the middle, no weapons, no interface, no lettering, no icons or labels, no border, no game screenshot, no hands. Full bleed landscape only.

## [operador](arte/operador.png)

Fundo opaco.

A sheet of nine highly expressive, original pixel-art character portraits for the small status-bar display of a 1990s science-fiction PC shooter. Perfect square 3 by 3 grid, nine equal square close ups edge to edge, no text, no borders or separators, matte jet black background under each head, no shoulders. The SAME character, new original design, a fierce adult female combat engineer with dark brown skin, square jaw, burgundy headband, black buzzed hair, rectangular metal ear protectors with tiny yellow lights, signature white diagonal war paint streak under both eyes, orange-red light from below on her cheeks. Very high contrast hand-dithered 32 by 32 chunky pixel-art face, as if scanned from a painted clay model at very low resolution. Looks like a real mid-1990s bitmap. Consistent face and lighting throughout, head fills each cell, brows and whites of eyes and clenched teeth very clearly readable. Row 1: facing directly forward, 1 eyes straight ahead with a stern focused expression, 2 glances to the LEFT side of the picture, 3 glances to the RIGHT side of the picture. Row 2: 1 fierce gritted teeth eyebrow furrow grimace looking forward while firing, 2 a wild grinning smile showing white teeth, 3 reacting in pain with eyes closed and open mouth. Row 3: same faces as row one looking center, left, right but after battle with soot and a small red scratch over her brow. Strong silhouette. No letters, no watermark, no frame. Character should look nothing like any specific existing person, celebrity, or video game protagonist.

## [paredes](arte/paredes.png)

Fundo opaco.

Make a perfectly square unlabelled tile atlas, FOUR columns and FOUR rows, 16 SQUARE textures fully touching WITHOUT gaps or separators, in a precise 4-by-4 grid of equally sized squares. These tiles are original texture art for an early 1990s 256-color DOS retro 3D first-person dungeon action game. A collection of gritty industrial gothic scarred steel and masonry. Each cell has the same width and height, 1/4 of canvas. ALL are completely front-on, flat orthographic texture maps, seamlessly tileable, no perspective, no floor, no horizon, no scene, no objects sticking out, no center focal design spanning multiple tiles. Medium value and bold saturated colors on the reliefs, sharp hand-pixelled, dark shadow grooves, strong rust and dry highlights. Crisp large details for low resolution, not fine noise. No writing or letters ANYWHERE. No copyrighted game assets, fully original.
STRICT reading order, four rows.
Row 1: a rusty olive military STEEL WALL PANEL with bolts and dark bevels | two silver green vent grilles under control panels with tiny red lights | inset vertical rusted copper cooling pipes | pale dirty gray segmented industrial concrete slabs with a narrow horizontal black groove.
Row 2: worn purple-gray LARGE granite brick wall | aged dark copper and red BRICKWORK | carved ocher demonic skull relief set in an ornate gothic square bronze plaque looking forward | a dark pointed gothic recess with glowing orange stained glass, basalt masonry surrounds.
Row 3: rusty blue-gray metal square FLOOR TILES seen from exactly overhead with bolts and worn edges | gray cracked slate flagstone slabs floor exactly overhead | grunge dark iron open grate with square holes | black and yellow worn bold diagonal industrial hazard stripes across the full square.
Row 4: orange red heavy blast door, two armored red steel plates meeting in the vertical middle, no text | a metal containment panel with glowing lime green toxic liquid leaking out | mechanical computer control wall with small bright turquoise inset screens, switches and tiny blinking lights, no lettering | a broad iron gothic door with a golden sun and chains, large ring and relief.
Output one full frame exactly 4 by 4, every one of the 16 separate tiles is square and directly abutting the next on all sides. No margins, no gutters, no captions.

## Renderização opcional no Windows

Use o SDK .NET 10 e o pacote Python imageio-ffmpeg. A partir de `arte/Forja`, execute os comandos com a versão desejada do painel.

```powershell
dotnet build Forja.csproj -c Release -m:1
python -B render.py
python -B render.py --sem-painel
```

Os filmes são gerados em `prontos/`. O renderizador trabalha offline e não aciona o visor.
