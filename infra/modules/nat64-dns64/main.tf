variable "prefix_64" {
  type    = string
  default = "64:ff9b::/96"
}

output "nat64_prefix" {
  value = var.prefix_64
}
