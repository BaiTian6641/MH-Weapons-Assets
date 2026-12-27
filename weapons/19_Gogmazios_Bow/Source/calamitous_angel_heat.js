/* Calamitous Angel • Gogma Artian V3.5 • Blockbench Free 5
 * Two temporary viewport textures. The project's canvases and UVs stay intact.
 */
(() => {
    const atlasUUID = 'b9130e16-28b1-544b-89b9-204f34dd451c'
    const controllerUUID = '0cf1d76d-4285-5ec1-a524-75038d81e46a'
    const events = ['select_mode', 'unselect_project', 'close_project']
    let active

    function surface(n, image) {
        const canvas = document.createElement('canvas')
        canvas.width = canvas.height = n
        const ctx = canvas.getContext('2d')
        const map = new THREE.CanvasTexture(canvas)
        map.generateMipmaps = false
        map.minFilter = map.magFilter = THREE.NearestFilter
        return {ctx, map, image: image || ctx.createImageData(n,n)}
    }

    function restore() {
        if (!active) return
        const {flat, pbr, color, light, oldColor, oldLight} = active
        if (flat.value === color.map) flat.value = oldColor
        if (pbr.emissiveMap === light.map) pbr.emissiveMap = oldLight
        color.map.dispose()
        light.map.dispose()
        active = null
    }

    function bind(base, flat, pbr) {
        const strip = Texture.all.find(t => t.name === 'emissive_anim.png')
        const zones = Texture.all.find(t => t.name === 'emission_zones.png')
        const n = base.width
        if (!n || !base.img?.naturalWidth || strip?.img?.naturalHeight !== 8*n) return
        const ground = base.canvas.getContext('2d').getImageData(0,0,n,n)
        const source = strip.canvas.getContext('2d')
        if (zones && zones.img?.naturalWidth !== n) return
        const mask = zones?.canvas.getContext('2d').getImageData(0,0,n,n).data
        const indices = []
        const tiers = []
        const frames = []
        for (let frame = 0; frame < 8; frame++) {
            const raw = source.getImageData(0,frame*n,n,n).data
            if (!frame) {
                for (let j=0; j<raw.length; j+=4) {
                    const tier = mask ? mask[j] / 32 : 0
                    if (mask ? tier > 0 && tier <= 7 : (raw[j] || raw[j+1] || raw[j+2])) {
                        indices.push(j)
                        tiers.push(tier)
                    }
                }
                if (!indices.length) return
            }
            const rgb = new Uint8Array(indices.length*3)
            indices.forEach((j,i) => {
                for (let c=0; c<3; c++) rgb[3*i+c] = raw[j+c]
            })
            frames.push(rgb)
        }
        const color = surface(n,ground)
        const light = surface(n)
        if (THREE.SRGBColorSpace) light.map.colorSpace = THREE.SRGBColorSpace
        active = {base, flat, pbr, color, light, indices, tiers, frames, original:ground.data.slice(),
                  oldColor:flat.value, oldLight:pbr.emissiveMap}
        flat.value = color.map
        pbr.emissiveMap = light.map
    }

    function draw() {
        const clip = Animation.selected?.name
        if (!Project || !Modes.animate ||
            (clip !== 'full_draw_charge_loop' && clip !== 'full_draw_and_release')) return restore()
        const base = Texture.all.find(t => t.uuid === atlasUUID)
        const driver = Group.all.find(g => g.uuid === controllerUUID)
        if (!base || !driver?.mesh) return restore()
        const {x,y,z} = driver.mesh.position
        if (x <= 0.000001) return restore()
        const flat = base.getOwnMaterial()?.uniforms?.map
        const pbr = base.getGroup()?.getMaterial()
        if (!flat || !pbr?.emissiveMap) return restore()
        if (active && (base !== active.base || pbr !== active.pbr ||
            flat.value !== active.color.map || pbr.emissiveMap !== active.light.map)) restore()
        if (!active) bind(base,flat,pbr)
        if (!active) return
        // The max-load cut is F72 in the shot and F0 in the hold.
        const seconds = Timeline.time - (clip === 'full_draw_and_release' ? 3 : 0)
        const frame = (Math.floor(seconds*10 + 1e-8) + 32) % 8
        const key = [frame,x,y,z].join(',')
        if (key === active.key) return
        active.key = key
        const {indices,tiers,frames,color,light,original} = active
        // In V3.5 the keys represent stages of heat, shared by RGB.
        // With the archived V3 project, retain the original channel timing.
        const rgb = frames[frame], legacy = [x,y,z]
        const gains = [0,x,.55*x+.45*y,.18*x+.82*y,.2*y+.8*z]
        const weights = [0,1,2,3,4,1,2,3]
        indices.forEach((j,i) => {
            const tier = tiers[i]
            const weight = gains[weights[tier]]
            for (let c=0; c<3; c++) {
                const v = Math.round(rgb[3*i+c]*(tier ? weight : legacy[c]))
                light.image.data[j+c] = v
                color.image.data[j+c] = tier ? original[j+c]*(1-weight)+v : Math.hypot(original[j+c],v)
            }
            light.image.data[j+3] = 255
        })
        for (const layer of [color,light]) {
            layer.ctx.putImageData(layer.image,0,0)
            layer.map.needsUpdate = true
        }
    }

    Plugin.register('calamitous_angel_heat', {
        title:'Calamitous Angel • Gogma Artian', author:'Tass', icon:'local_fire_department',
        description:'Plays the open bow’s embedded element on its eight tips and thin inner bevels.',
        min_version:'5.0.0', version:'1.1.0', variant:'both',
        onload() {
            Blockbench.on('display_animation_frame',draw)
            for (const name of events) Blockbench.on(name,restore)
        },
        onunload() {
            Blockbench.removeListener('display_animation_frame',draw)
            for (const name of events) Blockbench.removeListener(name,restore)
            restore()
        }
    })
})()
