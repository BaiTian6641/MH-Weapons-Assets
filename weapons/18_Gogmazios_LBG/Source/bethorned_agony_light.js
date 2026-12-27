/**
 * Local Blockbench 5 viewport driver for all Bethorned Agony finishes.
 * The four temporary volumes are children of keyed jet controls in the scene
 * graph only. Nothing is added to the outliner or to the saved model.
 */
(() => {
    const atlasID = 'd7a80221-9b6c-576e-9d34-1c331bdc3849'
    const railID = '6585feea-3b1f-5ec1-9870-29b2851f8628'
    const flashID = 'f23df4a4-c83d-5f85-a760-90a8d347e20c'
    const clips = new Set(['deploy_and_cock','deployed_aiming_idle','rapid_fire_recoil','drum_magazine_reload'])
    const jets = ['jet_ignition','jet_plume','jet_white_core','jet_needle']
    let cache

    function release() {
        if (!cache) return
        const {flat, metal, before, samplers, boxes} = cache
        if (flat.value === samplers[0].map) flat.value = before[0]
        if (metal.emissiveMap === samplers[1].map) metal.emissiveMap = before[1]
        samplers.forEach(s => s.map.dispose())
        for (const box of boxes) {
            box.removeFromParent()
            box.geometry.dispose()
            box.material.dispose()
        }
        cache = undefined
    }
    function allocate(n, original) {
        const sheet = document.createElement('canvas')
        sheet.width = sheet.height = n
        const context = sheet.getContext('2d')
        const data = original || context.createImageData(n,n)
        const map = new THREE.CanvasTexture(sheet)
        map.minFilter = map.magFilter = THREE.NearestFilter
        map.generateMipmaps = false
        return {context,data,map}
    }
    function prepare(base, flat, metal) {
        const mask = Texture.all.find(t => t.name === 'emission_zones.png')
        const anim = Texture.all.find(t => t.name === 'emissive_anim.png')
        const controls = jets.map(name => Group.all.find(g => g.name === name)?.mesh)
        if (!anim?.img?.naturalWidth || !mask?.img?.naturalWidth || controls.some(g => !g)) return
        const n = base.width
        function read(t, frame=0) {
            return t.canvas.getContext('2d').getImageData(0,frame*n,n,n)
        }
        const ground = read(base)
        const zones = read(mask).data
        const rail = []
        const samples = []
        for (let i = 0; i < zones.length; i+=4) {
            const slot = zones[i]/40
            if (slot === 1) rail.push(i)
            if (slot >= 2) samples[slot-2] = i
        }
        if (!rail.length || samples.length !== 4) return
        const frames = Array.from({length:8},(_,f) => {
            const pixels = read(anim,f).data
            return {line:rail.map(i => pixels.slice(i,i+3)), jet:samples.map(i => pixels.slice(i,i+3))}
        })
        const samplers = [allocate(n,ground),allocate(n)]
        const before = [flat.value,metal.emissiveMap]
        const boxes = controls.map(parent => {
            const box = new THREE.Mesh(new THREE.BoxGeometry(1,1,1),new THREE.MeshBasicMaterial({toneMapped:false}))
            box.visible = false
            box.no_export = true
            box.name = 'Bethorned light'
            parent.add(box)
            return box
        })
        cache = {base,flat,metal,before,boxes,rail,frames,samplers,original:ground.data.slice()}
        flat.value = samplers[0].map
        metal.emissiveMap = samplers[1].map
    }
    function display() {
        if (!Project || !Modes.animate || !clips.has(Animation.selected?.name)) return release()
        const base = Texture.all.find(t => t.uuid === atlasID)
        const rail = Group.all.find(g => g.uuid === railID)
        const flash = Group.all.find(g => g.uuid === flashID)
        if (!base || !rail?.mesh || !flash?.mesh) return release()
        const flat = base.getOwnMaterial()?.uniforms?.map
        const metal = base.getGroup()?.getMaterial()
        if (!flat || !metal?.emissiveMap) return release()
        if (cache && (cache.base !== base || cache.metal !== metal ||
            cache.samplers[0].map !== flat.value || cache.samplers[1].map !== metal.emissiveMap)) release()
        if (!cache) prepare(base,flat,metal)
        if (!cache) return
        // Zone 1 includes the recessed rail and the two shuttered cheeks.
        const power = Math.max(0,rail.mesh.position.x) ** .64
        // Blockbench internally substitutes 1e-5 for a zero scale.
        const size = Animation.selected.name === 'rapid_fire_recoil' ? flash.mesh.scale.z : 0
        const phase = Math.floor(Timeline.time*10 + 1e-7)%8
        const key = [phase,power,size].join('/')
        if (cache.key === key) return
        cache.key = key
        const frame = cache.frames[phase]
        const [pigment,emission] = cache.samplers.map(s => s.data.data)
        cache.rail.forEach((i,j) => {
            for (let c=0; c<3; c++) {
                const amount = Math.round(frame.line[j][c]*power)
                pigment[i+c] = Math.hypot(cache.original[i+c],amount)
                emission[i+c] = amount
            }
            emission[i+3] = 255
        })
        cache.boxes.forEach((box,j) => {
            box.visible = size > .001
            if (box.visible) {
                const rgb = Array.from(frame.jet[j],v => v/255*Math.min(1,size*1.28))
                box.material.color.setRGB(...rgb)
            }
        })
        for (const s of cache.samplers) {
            s.context.putImageData(s.data,0,0)
            s.map.needsUpdate = true
        }
    }
    const clean = ['select_mode','unselect_project','close_project']
    Plugin.register('bethorned_agony_light',{
        title:'Bethorned Agony • Sight and firing light',
        author:'Tass',icon:'bolt',version:'1.1.0',min_version:'5.0.0',variant:'both',
        description:'Plays the selected finish’s sight, vent and firing light in Animate mode.',
        onload() {
            Blockbench.on('display_animation_frame',display)
            clean.forEach(event => Blockbench.on(event,release))
        },
        onunload() {
            Blockbench.removeListener('display_animation_frame',display)
            clean.forEach(event => Blockbench.removeListener(event,release))
            release()
        }
    })
})()
