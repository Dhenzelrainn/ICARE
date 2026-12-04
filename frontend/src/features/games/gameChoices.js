export function shuffled(items) {
  const result = [...items]
  for (let index = result.length - 1; index > 0; index--) {
    const swapIndex = Math.floor(Math.random() * (index + 1))
    const previous = result[index]
    result[index] = result[swapIndex]
    result[swapIndex] = previous
  }
  return result
}
