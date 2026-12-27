/**
 * Local Blockbench 5 plug-in for the Ostrak Free project.
 * Only viewport samplers are replaced. The texture canvases, project
 * geometry, undo history and saved maps are never written.
 */
(() => {
    const atlasId = '42d4c8b0-d2fe-50d7-ac8e-b49304f6d056'
    const driverId = '9d637cc3-728d-5f3c-a3cb-5db6d98d7980'
    const allowed = new Set(['charge_unseal_l1_to_l3', 'level3_unsealed_loop', 'tcs_monolith_slam'])
    let state

    function canvasMap(n, image) {
        const canvas = document.createElement('canvas')
        canvas.width = canvas.height = n
        const ctx = canvas.getContext('2d')
        const frame = image || ctx.createImageData(n,n)
        const map = new THREE.CanvasTexture(canvas)
        map.magFilter = map.minFilter = THREE.NearestFilter
        map.generateMipmaps = false
        return {ctx, map, frame}
    }

    function release() {
        if (!state) return
        const {flat, pbr, original, pixels, pigment, emission} = state
        if (flat.uniforms.map.value === pixels.map) flat.uniforms.map.value = original.flat
        if (pbr.map === pigment.map) pbr.map = original.albedo
        if (pbr.emissiveMap === emission.map) pbr.emissiveMap = original.pbr
        pixels.map.dispose()
        pigment.map.dispose()
        emission.map.dispose()
        state = undefined
    }

    function bind(base, flat, pbr) {
        const find = name => Texture.all.find(t => t.name === name)
        const order = find('groove_order.png')
        const strip = find('emissive_anim.png')
        const n = base.width
        if (!(n && base.img.naturalWidth && order?.img.naturalWidth && strip?.img.naturalWidth)) return
        const field = order.canvas.getContext('2d').getImageData(0,0,n,n).data
        const active = []
        for (let j=0; j<field.length; j+=4) if (field[j]) active.push(j)
        if (active.length === 0) return
        const ink = strip.canvas.getContext('2d')
        const beats = Array.from({length:8}, (_, i) => {
            const rgb = ink.getImageData(0,i*n,n,n).data
            const lookup = new Uint8Array(active.length*3)
            active.forEach((j,k) => {
                for (let c=0; c<3; c++) lookup[3*k+c] = rgb[j+c]
            })
            return lookup
        })
        const albedo = base.canvas.getContext('2d').getImageData(0,0,n,n)
        const ground = albedo.data.slice()
        const pixels = canvasMap(n,albedo)
        const emission = canvasMap(n)
        const pigment = canvasMap(n,base.canvas.getContext('2d').getImageData(0,0,n,n))
        const original = {flat:flat.uniforms.map.value, pbr:pbr.emissiveMap, albedo:pbr.map}
        if (pbr.map) {
            if ('colorSpace' in pbr.map) pigment.map.colorSpace = pbr.map.colorSpace
            else pigment.map.encoding = pbr.map.encoding
        }
        flat.uniforms.map.value = pixels.map
        pbr.map = pigment.map
        pbr.emissiveMap = emission.map
        state = {base, flat, pbr, original, pixels, pigment, emission, ground, field, active, beats}
    }

    function display() {
        if (!Project || !Modes.animate || !allowed.has(Animation.selected?.name)) return release()
        const base = Texture.all.find(t => t.uuid === atlasId)
        const driver = Group.all.find(g => g.uuid === driverId)
        if (!base || !driver?.mesh) return release()
        const {x:front,y:power,z:crest} = driver.mesh.position
        if (power <= 0) return release()
        const flat = base.getOwnMaterial()
        const pbr = base.getGroup()?.getMaterial()
        if (!pbr || !flat?.uniforms?.map) return release()
        if (state && (state.base !== base || state.pbr !== pbr ||
            pbr.map !== state.pigment.map || pbr.emissiveMap !== state.emission.map ||
            flat.uniforms.map.value !== state.pixels.map)) release()
        if (!state) bind(base, flat, pbr)
        if (!state) return
        const k = Math.floor(10*Timeline.time)%8
        const key = [front,power,crest,k].join(',')
        if (state.key === key) return
        state.key = key
        const {active,field,pixels,pigment,emission,ground,beats} = state
        const rgb = beats[k]
        // Frame 2 contains the four original pigment stops for the open
        // weapon. A common scalar preserves the hue of every element.
        const peak = beats[2]
        active.forEach((j,i) => {
            const gain = power*Math.max(0,Math.min(1,(front*278-field[j])/46))
            const strength = Math.min(1,gain*(.76+.24*crest))
            const amount = Math.min(1,gain*1.62)
            for (let c=0; c<3; c++) {
                const light = Math.round(strength*rgb[3*i+c])
                const baseColor = (1-amount)*ground[j+c]+.57*amount*peak[3*i+c]
                pigment.frame.data[j+c] = baseColor
                emission.frame.data[j+c] = light
                pixels.frame.data[j+c] = Math.hypot(baseColor, light)
            }
            emission.frame.data[j+3] = 255
        })
        for (const part of [pixels,pigment,emission]) {
            part.ctx.putImageData(part.frame,0,0)
            part.map.needsUpdate = true
        }
    }

    Plugin.register('ostrak_unseal', {
        title:'Ostrak Unsealing',
        author:'Tass',
        description:'Plays the engraved elemental charge from the open Ostrak Great Sword project.',
        icon:'local_fire_department',
        version:'1.1.0',
        min_version:'5.0.0',
        variant:'both',
        onload() {
            Blockbench.on('display_animation_frame',display)
            Blockbench.on('unselect_project',release)
            Blockbench.on('select_mode',release)
            Blockbench.on('close_project',release)
        },
        onunload() {
            Blockbench.removeListener('display_animation_frame',display)
            for (const name of ['unselect_project','select_mode','close_project']) Blockbench.removeListener(name,release)
            release()
        }
    })
})()
