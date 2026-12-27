const $ = s => document.querySelector(s)
const input = $('textarea'), log = $('#messages'), error = $('[role=alert]')
const mobile = matchMedia('(max-width:760px)')
let id = null, busy = false
function sidebar() { document.body.classList.toggle('closed', mobile.matches) }
sidebar()
mobile.onchange = sidebar
$('#menu').onclick = $('#shade').onclick = () => document.body.classList.toggle('closed')

function update() {
  input.style.height = 'auto'
  input.style.height = input.scrollHeight + 'px'
  $('#send').disabled = busy || !input.value.trim()
}
input.oninput = update
input.onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    $('form').requestSubmit()
  }
}
for (const button of document.querySelectorAll('[data-prompt]')) {
  button.onclick = () => {
    input.value = button.dataset.prompt
    input.focus()
    update()
  }
}
function message(role, text) {
  const item = document.createElement('div')
  item.className = role
  item.textContent = text
  log.append(item)
  log.scrollTop = log.scrollHeight
  return item
}
async function get(path) {
  const response = await fetch('/api/chats' + path)
  if (!response.ok) throw Error('Unable to load chat history. Try refreshing.')
  return response.json()
}
function highlight() {
  for (const b of document.querySelectorAll('nav button'))
    b.classList.toggle('active', b.dataset.id === id)
}
async function refresh() {
  try {
    const chats = await get('')
    const nav = $('nav')
    nav.replaceChildren()
    if (!chats.length) nav.innerHTML = '<p>No chats yet</p>'
    for (const chat of chats) {
      const b = document.createElement('button')
      b.innerHTML = '<svg><use href="#bubble"/></svg><span></span>'
      b.lastChild.textContent = b.title = chat.title
      b.dataset.id = chat.id
      b.onclick = () => openChat(chat.id, chat.title)
      nav.append(b)
    }
    highlight()
  } catch (e) { error.textContent = e.message }
}
async function openChat(next, title) {
  if (busy) return
  busy = true
  error.textContent = ''
  try {
    const turns = next ? await get('/' + next) : []
    id = next
    $('#title').textContent = title
    $('main').classList.toggle('talk', !!id)
    log.replaceChildren()
    for (const [q,a] of turns) {
      message('user', q)
      message('bot', a)
    }
    highlight()
    if (mobile.matches) sidebar()
    input.value = ''
    input.focus()
  } catch (e) { error.textContent = e.message }
  finally { busy = false; update() }
}
$('#new').onclick = () => openChat(null, 'New chat')
$('form').onsubmit = async e => {
  e.preventDefault()
  const question = input.value.trim()
  if (busy || !question) return
  busy = true
  error.textContent = input.value = ''
  input.readOnly = true
  update()
  $('main').classList.add('talk')
  const prompt = message('user', question)
  const reply = message('bot', 'Thinking…')
  let answer = '', saved = false
  try {
    const response = await fetch('/api/chat', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id, message:question})
    })
    if (!response.ok) throw Error('Could not send. Refresh and try again.')
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    while (true) {
      const {done,value} = await reader.read()
      if (done) break
      const lines = (buffer + value).split('\n')
      buffer = lines.pop()
      for (const line of lines) {
        const part = JSON.parse(line)
        if (part.error) throw Error(part.error)
        if (part.text) {
          const follow = log.scrollHeight - log.clientHeight - log.scrollTop < 90
          answer += part.text
          reply.textContent = answer
          if (follow) log.scrollTop = log.scrollHeight
        }
        if (part.id) {
          if (!id) $('#title').textContent = question.slice(0,64)
          id = part.id
          saved = true
          refresh()
        }
      }
    }
    if (!saved) throw Error('Connection interrupted. Check history before retrying.')
  } catch (err) {
    error.textContent = err.message
    if (!answer) {
      prompt.remove()
      reply.remove()
      $('main').classList.toggle('talk', !!id)
    } else reply.append('\n[Save unconfirmed]')
    input.value = question
  } finally {
    busy = input.readOnly = false
    update()
    input.focus()
  }
}
refresh()
