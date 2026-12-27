/**
 * Blockbench Free preview for the Promised Abyss V3.5 Artian finishes.
 * The active file supplies the palette. No canvas in the project is edited.
 */
(() => {
    const materialId = '89213a17-9521-5649-9c72-6663a719c957'
    const rigId = '081677f0-94a9-506e-80fa-e93e6345d1de'
    const activeClips = new Set(['morph_to_axe', 'axe_idle_charged', 'axe_saed_unleash'])
    let state

    function sampler(size, source) {
        const sheet = document.createElement('canvas')
        sheet.width = sheet.height = size
        const ctx = sheet.getContext('2d')
        const map = new THREE.CanvasTexture(sheet)
        map.minFilter = map.magFilter = THREE.NearestFilter
        map.generateMipmaps = false
        return {map, ctx, image:source || ctx.createImageData(size, size)}
    }

    function clear() {
        if (!state) return
        const {samplers, oldFlat, oldLight, oldPaint, flat, metal} = state
        if (flat.value === samplers[0].map) flat.value = oldFlat
        if (metal.emissiveMap === samplers[1].map) metal.emissiveMap = oldLight
        if (metal.map === samplers[2].map) metal.map = oldPaint
        for (const s of samplers) s.map.dispose()
        state = null
    }

    function prepare(base, flat, metal) {
        const strip = Texture.all.find(t => t.name === 'emissive_anim.png')
        const zones = Texture.all.find(t => t.name === 'charge_zones.png')
        const hot = Texture.all.find(t => t.name === 'albedo.png')
        if (![base,zones,strip,hot].every(t => t?.img?.naturalWidth)) return
        const n = base.width
        const read = (t, k) => t.canvas.getContext('2d').getImageData(0,k*n,n,n)
        const ground = read(base,0)
        const mask = read(zones,0).data
        const indices = []
        for (let j=0; j<mask.length; j+=4) if (mask[j]) indices.push(j)
        if (!indices.length) return
        // Keep only the four illuminated families and their UV extrusion.
        const frames = Array.from({length:8}, (_,i) => {
            const data = read(strip,i).data
            const rgb = new Uint8Array(indices.length*3)
            indices.forEach((j,p) => {
                for (let c=0; c<3; c++) rgb[3*p+c] = data[j+c]
            })
            return rgb
        })
        const samplers = [sampler(n,ground),sampler(n),sampler(n,read(base,0))]
        samplers[2].map.colorSpace = metal.map.colorSpace
        state = {base,flat,metal,indices,mask,frames,samplers,paint:ground.data.slice(),
                 charged:read(hot,0).data,oldFlat:flat.value,oldLight:metal.emissiveMap,oldPaint:metal.map}
        flat.value = samplers[0].map
        metal.emissiveMap = samplers[1].map
        metal.map = samplers[2].map
    }

    function frame() {
        if (!Project || !Modes.animate || !activeClips.has(Animation.selected?.name)) return clear()
        const base = Texture.all.find(t => t.uuid===materialId)
        const control = Group.all.find(g => g.uuid===rigId)
        if (!base || !control?.mesh) return clear()
        const {x,y,z} = control.mesh.position
        if (Math.max(x,y,z)<=0) return clear()
        const metal = base.getGroup()?.getMaterial()
        const flat = base.getOwnMaterial()?.uniforms?.map
        if (!flat || !metal?.map || !metal.emissiveMap) return clear()
        if (state && (state.base!==base || state.metal!==metal ||
            state.samplers[0].map!==flat.value || state.samplers[1].map!==metal.emissiveMap ||
            state.samplers[2].map!==metal.map)) clear()
        if (!state) prepare(base,flat,metal)
        if (!state) return
        const phase = Math.floor(Timeline.time*10 + 1e-7)%8
        const key = [phase,x,y,z].join(',')
        if (key===state.key) return
        state.key = key
        const {indices,mask,paint,charged,samplers,frames} = state
        const colour = samplers[0].image.data
        const glow = samplers[1].image.data
        const surface = samplers[2].image.data
        const weights = [0,x,y,y,z]
        indices.forEach((j,p) => {
            const gain = weights[mask[j]/50]
            const tint = Math.min(1,1.55*gain)
            for (let c=0; c<3; c++) {
                const light = Math.min(255,Math.floor(gain*frames[phase][3*p+c]+.500001))
                surface[j+c] = paint[j+c]*(1-tint)+charged[j+c]*.48*tint
                colour[j+c] = Math.hypot(surface[j+c],light)
                glow[j+c] = light
            }
            glow[j+3] = 255
        })
        for (const s of samplers) {
            s.ctx.putImageData(s.image,0,0)
            s.map.needsUpdate = true
        }
    }

    const events = ['select_mode','unselect_project','close_project']
    Plugin.register('promised_abyss_charge', {
        title:'Promised Abyss • Charge', author:'Tass', icon:'bolt',
        description:'Synchronizes the skull, seals, inscriptions, five phials and heated bevels using the open Artian finish.',
        min_version:'5.0.0', version:'1.1.0', variant:'both',
        onload() {
            Blockbench.on('display_animation_frame',frame)
            for (const event of events) Blockbench.on(event,clear)
        },
        onunload() {
            Blockbench.removeListener('display_animation_frame',frame)
            for (const event of events) Blockbench.removeListener(event,clear)
            clear()
        }
    })
})()
